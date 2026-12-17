import base64
import io
from datetime import timedelta

import qrcode
import qrcode.image.svg
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.views import PasswordChangeView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_otp import login as otp_login
from django_otp.plugins.otp_totp.models import TOTPDevice

from .models import Kirjautumisyritys

ISTUNTO_ODOTTAA = "tili_odottaa_otp"
ISTUNTO_SEURAAVA = "tili_seuraava"


def _ip(request):
    # NGINX välittää alkuperäisen osoitteen X-Real-IP-otsakkeessa.
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")


def _lukittu(tunnus, ip):
    raja = timezone.now() - timedelta(minutes=settings.KIRJAUTUMINEN_LUKITUS_MIN)
    epaonnistuneet = Kirjautumisyritys.objects.filter(aika__gte=raja, onnistui=False)
    maksimi = settings.KIRJAUTUMINEN_MAX_YRITYKSET
    return (
        epaonnistuneet.filter(tunnus__iexact=tunnus).count() >= maksimi
        or (ip and epaonnistuneet.filter(ip=ip).count() >= maksimi * 3)
    )


def _seuraava(request, oletus="/"):
    kohde = request.session.get(ISTUNTO_SEURAAVA) or oletus
    if url_has_allowed_host_and_scheme(kohde, allowed_hosts={request.get_host()}):
        return kohde
    return oletus


def kirjaudu(request):
    if request.method == "GET":
        if request.GET.get("next"):
            request.session[ISTUNTO_SEURAAVA] = request.GET["next"]
        return render(request, "tili/kirjaudu.html")

    tunnus = request.POST.get("tunnus", "").strip()
    salasana = request.POST.get("salasana", "")
    ip = _ip(request)
    if _lukittu(tunnus, ip):
        messages.error(request, "Liian monta epäonnistunutta yritystä. Yritä myöhemmin uudelleen.")
        return render(request, "tili/kirjaudu.html", {"tunnus": tunnus}, status=429)

    kayttaja = authenticate(request, username=tunnus, password=salasana)
    Kirjautumisyritys.objects.create(tunnus=tunnus[:150], ip=ip, onnistui=kayttaja is not None)
    if kayttaja is None:
        messages.error(request, "Väärä käyttäjätunnus tai salasana.")
        return render(request, "tili/kirjaudu.html", {"tunnus": tunnus}, status=401)

    if TOTPDevice.objects.devices_for_user(kayttaja, confirmed=True).exists():
        request.session[ISTUNTO_ODOTTAA] = kayttaja.pk
        return redirect("tili:vahvista")

    login(request, kayttaja)
    return redirect(_seuraava(request))


def vahvista(request):
    kayttaja_id = request.session.get(ISTUNTO_ODOTTAA)
    if not kayttaja_id:
        return redirect("tili:kirjaudu")
    kayttaja = get_user_model().objects.filter(pk=kayttaja_id, is_active=True).first()
    if kayttaja is None:
        return redirect("tili:kirjaudu")

    if request.method == "POST":
        koodi = request.POST.get("koodi", "").replace(" ", "")
        ip = _ip(request)
        if _lukittu(kayttaja.get_username(), ip):
            messages.error(request, "Liian monta epäonnistunutta yritystä. Yritä myöhemmin uudelleen.")
            return render(request, "tili/vahvista.html", status=429)
        for laite in TOTPDevice.objects.devices_for_user(kayttaja, confirmed=True):
            if laite.verify_token(koodi):
                seuraava = _seuraava(request)
                login(request, kayttaja)
                otp_login(request, laite)
                Kirjautumisyritys.objects.create(tunnus=kayttaja.get_username(), ip=ip, onnistui=True)
                return redirect(seuraava)
        Kirjautumisyritys.objects.create(tunnus=kayttaja.get_username(), ip=ip, onnistui=False)
        messages.error(request, "Koodi ei kelpaa.")
    return render(request, "tili/vahvista.html")


@require_POST
def kirjaudu_ulos(request):
    logout(request)
    return redirect("tili:kirjaudu")


def _qr_svg(data):
    kuva = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=8)
    puskuri = io.BytesIO()
    kuva.save(puskuri)
    return "data:image/svg+xml;base64," + base64.b64encode(puskuri.getvalue()).decode()


def otp_kayttoonotto(request):
    """Todentajasovelluksen (TOTP) käyttöönotto. Tehdään omalla palvelimella, QR-koodi piirretään paikallisesti."""
    kayttaja = request.user
    if TOTPDevice.objects.devices_for_user(kayttaja, confirmed=True).exists() and kayttaja.is_verified():
        messages.info(request, "Kaksivaiheinen tunnistautuminen on jo käytössä.")
        return redirect("loki:etusivu")

    laite = TOTPDevice.objects.filter(user=kayttaja, confirmed=False).first()
    if laite is None:
        laite = TOTPDevice.objects.create(user=kayttaja, name="Todentajasovellus", confirmed=False)

    if request.method == "POST":
        koodi = request.POST.get("koodi", "").replace(" ", "")
        if laite.verify_token(koodi):
            laite.confirmed = True
            laite.save()
            otp_login(request, laite)
            messages.success(request, "Kaksivaiheinen tunnistautuminen otettu käyttöön.")
            return redirect("loki:etusivu")
        messages.error(request, "Koodi ei kelpaa. Tarkista puhelimen kellonaika ja yritä uudelleen.")

    salaisuus = base64.b32encode(laite.bin_key).decode()
    return render(
        request,
        "tili/otp_kayttoonotto.html",
        {"qr": _qr_svg(laite.config_url), "salaisuus": salaisuus},
    )


class SalasananVaihto(PasswordChangeView):
    template_name = "tili/salasana.html"
    success_url = reverse_lazy("loki:etusivu")

    def form_valid(self, form):
        messages.success(self.request, "Salasana vaihdettu.")
        return super().form_valid(form)


def asetukset(request):
    laitteita = TOTPDevice.objects.devices_for_user(request.user, confirmed=True).count()
    return render(request, "tili/asetukset.html", {"otp_kaytossa": laitteita > 0})
