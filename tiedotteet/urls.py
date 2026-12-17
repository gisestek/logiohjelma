from django.urls import path

from . import views

app_name = "tiedotteet"

urlpatterns = [
    path("<slug:tunnus>/", views.lista, name="lista"),
    path("<slug:tunnus>/lukemattomat.json", views.lukemattomat, name="lukemattomat"),
    path("<slug:tunnus>/<int:pk>/kuittaa/", views.kuittaa, name="kuittaa"),
]
