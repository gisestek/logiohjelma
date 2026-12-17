from django.urls import path

from . import views

app_name = "tili"

urlpatterns = [
    path("kirjaudu/", views.kirjaudu, name="kirjaudu"),
    path("vahvista/", views.vahvista, name="vahvista"),
    path("ulos/", views.kirjaudu_ulos, name="kirjaudu_ulos"),
    path("kaksivaiheinen/", views.otp_kayttoonotto, name="otp_kayttoonotto"),
    path("salasana/", views.SalasananVaihto.as_view(), name="salasana"),
    path("asetukset/", views.asetukset, name="asetukset"),
]
