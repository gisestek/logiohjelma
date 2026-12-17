"""Valittu harjoitus pidetään istunnossa, kunnes käyttäjä poistuu siitä asetuksista."""
from .models import Harjoitus

ISTUNTO_AVAIN = "valittu_harjoitus"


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
        return None


def valittu(request):
    tunnus = request.session.get(ISTUNTO_AVAIN) if hasattr(request, "session") else None
    if not tunnus:
        return None
    return Harjoitus.objects.filter(tunnus=tunnus).first()


def konteksti(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    return {"valittu_harjoitus": valittu(request)}
