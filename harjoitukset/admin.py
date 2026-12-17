from django.contrib import admin

from .models import (
    Akku,
    Antenni,
    Asema,
    Harjoitus,
    Havainto,
    Kuva,
    Radio,
    Sahko,
    Sijainti,
    Suunnitelma,
    Syotto,
    Tarkistuskohta,
    Viestiperusteet,
    Vuoro,
    Vuoronvaihto,
)


class SijaintiInline(admin.StackedInline):
    model = Sijainti
    extra = 0


def _rivit(malli):
    return type(f"{malli.__name__}Inline", (admin.TabularInline,), {"model": malli, "extra": 0})


@admin.register(Asema)
class AsemaAdmin(admin.ModelAdmin):
    list_display = ("tunnus", "kutsut", "harjoitus", "tyyppi", "vastaava")
    list_filter = ("harjoitus", "tyyppi")
    search_fields = ("tunnus", "kutsut")
    filter_horizontal = ("operaattorit",)
    inlines = [SijaintiInline] + [_rivit(m) for m in (Radio, Antenni, Syotto, Akku, Sahko, Suunnitelma, Havainto, Kuva, Vuoro)]


class AsemaInline(admin.TabularInline):
    model = Asema
    extra = 0
    fields = ("tunnus", "kutsut", "tyyppi", "vastaava")
    show_change_link = True


@admin.register(Harjoitus)
class HarjoitusAdmin(admin.ModelAdmin):
    list_display = ("nimi", "tunnus", "alku", "loppu", "lukittu")
    prepopulated_fields = {"tunnus": ("nimi",)}
    filter_horizontal = ("johto",)
    inlines = [AsemaInline, _rivit(Tarkistuskohta)]


@admin.register(Viestiperusteet)
class ViestiperusteetAdmin(admin.ModelAdmin):
    list_display = ("harjoitus", "versio", "alkuperainen_nimi", "ladattu", "ladannut")
    exclude = ("sisalto",)


@admin.register(Vuoronvaihto)
class VuoronvaihtoAdmin(admin.ModelAdmin):
    list_display = ("aika", "asema", "luovutettu_vuoro", "uusi_vuoro", "kirjaaja")
    list_filter = ("asema__harjoitus",)
