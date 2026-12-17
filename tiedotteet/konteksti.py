from .models import Tiedote


def tiedotteet(request):
    """Lukemattomat tiedotteet valitussa harjoituksessa yläpalkkiin."""
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    from harjoitukset.valinta import valittu

    h = valittu(request)
    if not h:
        return {}
    qs = Tiedote.lukemattomat(request.user, h)
    return {"lukemattomia": qs.count(), "kiireelliset": list(qs.filter(kiireellinen=True)[:3])}
