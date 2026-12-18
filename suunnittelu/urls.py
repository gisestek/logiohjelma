from django.urls import path

from . import views

app_name = "suunnittelu"

urlpatterns = [
    path("<slug:tunnus>/", views.lista, name="lista"),
    path("<slug:tunnus>/<int:pk>/", views.editori, name="editori"),
    path("<slug:tunnus>/<int:pk>/asetukset/", views.asetukset, name="asetukset"),
    path("<slug:tunnus>/<int:pk>/ikkuna/", views.ikkuna, name="ikkuna_uusi"),
    path("<slug:tunnus>/<int:pk>/ikkuna/<int:ikkuna_pk>/", views.ikkuna, name="ikkuna"),
    path("<slug:tunnus>/<int:pk>/taulukko/", views.taulukko, name="taulukko"),
    path("<slug:tunnus>/<int:pk>/toista/", views.kopioi_ikkuna_paivat, name="toista"),
    path("<slug:tunnus>/<int:pk>/vienti.xlsx", views.vienti, name="vienti"),
    path("<slug:tunnus>/<int:pk>/julkaise/", views.julkaise, name="julkaise"),
    path("<slug:tunnus>/<int:pk>/poista/", views.poista, name="poista"),
]
