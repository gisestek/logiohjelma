"""Valittu harjoitus pidetään istunnossa, kunnes käyttäjä poistuu siitä asetuksista."""
from .models import Harjoitus

ISTUNTO_AVAIN = "valittu_harjoitus"
AKTIIVINEN_AVAIN = "aktiivinen_asema"


class ValittuHarjoitus:
    """Kun käyttäjä avaa harjoituksen sivun, harjoitus valitaan istuntoon."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        tunnus = view_kwargs.get("tunnus")
        if tunnus and request.user.is_authenticated and request.session.get(ISTUNTO_AVAIN) != tunnus:
            if Harjoitus.objects.filter(tunnus=tunnus).exists():
                request.session[ISTUNTO_AVAIN] = tunnus
                request.session.pop(AKTIIVINEN_AVAIN, None)
        return None


def valittu(request):
    tunnus = request.session.get(ISTUNTO_AVAIN) if hasattr(request, "session") else None
    if not tunnus:
        return None
    return Harjoitus.objects.filter(tunnus=tunnus).first()


def aktiivinen(request):
    """Asema, jolla käyttäjä operoi (operointitila), tai None."""
    pk = request.session.get(AKTIIVINEN_AVAIN) if hasattr(request, "session") else None
    if not pk:
        return None
    from .models import Asema

    a = Asema.objects.select_related("harjoitus").filter(pk=pk, harjoitus__tunnus=request.session.get(ISTUNTO_AVAIN)).first()
    if a is None or not a.voi_kirjata(request.user):
        request.session.pop(AKTIIVINEN_AVAIN, None)
        return None
    return a


def konteksti(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    return {"valittu_harjoitus": valittu(request), "aktiivinen_asema": aktiivinen(request)}
