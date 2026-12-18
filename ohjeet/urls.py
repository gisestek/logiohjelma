from django.urls import path

from . import views

app_name = "ohjeet"

urlpatterns = [
    path("", views.hakemisto, name="hakemisto"),
    path("uusi/", views.muokkaa, name="uusi"),
    path("<slug:tunnus>/", views.sivu, name="sivu"),
    path("<slug:tunnus>/muokkaa/", views.muokkaa, name="muokkaa"),
]
