from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path

from harjoitukset.views import media

admin.site.site_header = "Yhteysloki – ylläpito"
admin.site.site_title = "Yhteysloki"


def terveys(request):
    return HttpResponse("ok", content_type="text/plain")


urlpatterns = [
    path("terveys/", terveys, name="terveys"),
    path("yllapito/", admin.site.urls),
    path("media/<path:polku>", media, name="media"),
    path("tili/", include("tili.urls")),
    path("harjoitukset/", include("harjoitukset.urls")),
    path("tiedotteet/", include("tiedotteet.urls")),
    path("ohjeet/", include("ohjeet.urls")),
    path("lomakkeet/", include("lomakkeet.urls")),
    path("suunnittelu/", include("suunnittelu.urls")),
    path("", include("loki.urls")),
]
