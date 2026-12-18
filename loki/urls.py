from django.urls import path

from . import views

app_name = "loki"

urlpatterns = [
    path("", views.etusivu, name="etusivu"),
    path("operointi/", views.operointi, name="operointi"),
    path("operointi/aloita/<int:asema_pk>/", views.operointi_aloita, name="operointi_aloita"),
    path("operointi/lopeta/", views.operointi_lopeta, name="operointi_lopeta"),
    path("h/<slug:tunnus>/loki/", views.loki, name="loki"),
    path("h/<slug:tunnus>/kirjaa/", views.kirjaa, name="kirjaa"),
    path("h/<slug:tunnus>/loki/poista/", views.massapoisto, name="massapoisto"),
    path("h/<slug:tunnus>/tuonti/", views.tuonti, name="tuonti"),
    path("h/<slug:tunnus>/tuonti/<int:pk>/", views.tuonti_esikatselu, name="tuonti_esikatselu"),
    path("h/<slug:tunnus>/tuonti/<int:pk>/kumoa/", views.tuonti_kumoa, name="tuonti_kumoa"),
    path("h/<slug:tunnus>/vienti.<str:muoto>", views.vienti, name="vienti"),
    path("h/<slug:tunnus>/kartta/", views.kartta, name="kartta"),
    path("h/<slug:tunnus>/kartta.json", views.kartta_data, name="kartta_data"),
    path("h/<slug:tunnus>/matriisi/", views.matriisi, name="matriisi"),
    path("yhteys/<int:pk>/", views.muokkaa, name="muokkaa"),
    path("yhteys/<int:pk>/poista/", views.poista, name="poista"),
    path("karttatiilet/<path:nimi>", views.karttatiedosto, name="karttatiedosto"),
]
