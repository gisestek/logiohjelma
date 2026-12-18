from django.urls import path

from . import views

app_name = "harjoitukset"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("poistu/", views.poistu, name="poistu"),
    path("uusi/", views.harjoitus_muokkaa, name="uusi"),
    path("koordinaatti/", views.koordinaatti, name="koordinaatti"),
    path("<slug:tunnus>/", views.harjoitus, name="harjoitus"),
    path("<slug:tunnus>/muokkaa/", views.harjoitus_muokkaa, name="muokkaa"),
    path("<slug:tunnus>/viestiperusteet/", views.viestiperusteet, name="viestiperusteet"),
    path("<slug:tunnus>/viestiperusteet/v<int:versio>/", views.viestiperusteet, name="viestiperusteet_versio"),
    path("<slug:tunnus>/viestiperusteet/v<int:versio>/lataa/", views.viestiperusteet_lataa, name="viestiperusteet_lataa"),
    path("<slug:tunnus>/tarkistuslista/", views.tarkistuslista, name="tarkistuslista"),
    path("<slug:tunnus>/asemakortit/", views.asemakortit_tulosta, name="kortit_tulosta"),
    path("<slug:tunnus>/vienti.xlsx", views.harjoitus_vienti, name="vienti"),
    path("<slug:tunnus>/asemat/uusi/", views.asema_muokkaa, name="asema_uusi"),
    path("<slug:tunnus>/asemat/<int:pk>/vuoronvaihto/", views.vuoronvaihto, name="vuoronvaihto"),
    path("<slug:tunnus>/asemat/<int:pk>/vuorot/uusi/", views.vuoro_muokkaa, name="vuoro_uusi"),
    path("<slug:tunnus>/asemat/<int:pk>/vuorot/<int:vuoro_pk>/", views.vuoro_muokkaa, name="vuoro"),
    path("<slug:tunnus>/asemat/kopioi/<int:lahde_pk>/", views.kopioi_asema, name="kopioi_asema"),
    path("<slug:tunnus>/asemat/<int:pk>/", views.asema, name="asema"),
    path("<slug:tunnus>/asemat/<int:pk>/muokkaa/", views.asema_muokkaa, name="asema_muokkaa"),
    path("<slug:tunnus>/asemat/<int:pk>/kortti/", views.kortti_muokkaa, name="kortti"),
    path("<slug:tunnus>/asemat/<int:pk>/kuvat/", views.kuva_lisaa, name="kuva_lisaa"),
    path("<slug:tunnus>/asemat/<int:pk>/kuvat/<int:kuva_pk>/", views.kuva_muokkaa, name="kuva"),
]
