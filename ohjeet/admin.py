from django.contrib import admin

from .models import Ohjesivu


@admin.register(Ohjesivu)
class OhjesivuAdmin(admin.ModelAdmin):
    list_display = ("otsikko", "tunnus", "jarjestys", "muokattu", "muokkaaja")
