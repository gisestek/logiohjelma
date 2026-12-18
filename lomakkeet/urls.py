from django.urls import path

from . import views

app_name = "lomakkeet"

urlpatterns = [
    path("<slug:tunnus>/", views.hakemisto, name="hakemisto"),
    path("<slug:tunnus>/tulosta/", views.tulosta, name="tulosta"),
    path("<slug:tunnus>/<slug:laji>/", views.lista, name="lista"),
    path("<slug:tunnus>/<slug:laji>/uusi/", views.muokkaa, name="uusi"),
    path("<slug:tunnus>/<slug:laji>/<int:pk>/", views.muokkaa, name="muokkaa"),
    path("<slug:tunnus>/<slug:laji>/<int:pk>/poista/", views.poista, name="poista"),
]
