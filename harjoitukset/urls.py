from django.urls import path

from . import views

app_name = "harjoitukset"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("uusi/", views.harjoitus_muokkaa, name="uusi"),
    path("koordinaatti/", views.koordinaatti, name="koordinaatti"),
    path("<slug:tunnus>/", views.harjoitus, name="harjoitus"),
    path("<slug:tunnus>/muokkaa/", views.harjoitus_muokkaa, name="muokkaa"),
    path("<slug:tunnus>/asemat/uusi/", views.asema_muokkaa, name="asema_uusi"),
    path("<slug:tunnus>/asemat/<int:pk>/", views.asema, name="asema"),
    path("<slug:tunnus>/asemat/<int:pk>/muokkaa/", views.asema_muokkaa, name="asema_muokkaa"),
]
