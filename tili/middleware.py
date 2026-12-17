from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

VAPAAT = ("/tili/kirjaudu/", "/tili/vahvista/", "/terveys/", "/static/")


class VaadiKirjautuminen:
    """Kaikki sivut vaativat kirjautumisen ja (asetuksen mukaan) kaksivaiheisen tunnistautumisen."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        polku = request.path
        if polku.startswith(VAPAAT):
            return self.get_response(request)
        kayttaja = request.user
        if not kayttaja.is_authenticated:
            return redirect(f"{reverse('tili:kirjaudu')}?next={request.get_full_path()}")
        if settings.OTP_PAKOLLINEN and not kayttaja.is_verified():
            sallitut = (reverse("tili:otp_kayttoonotto"), reverse("tili:kirjaudu_ulos"))
            if polku not in sallitut:
                return redirect("tili:otp_kayttoonotto")
        return self.get_response(request)
