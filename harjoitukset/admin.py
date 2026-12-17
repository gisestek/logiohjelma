from django.contrib import admin

from .models import Asema, Harjoitus, Sijainti


class SijaintiInline(admin.StackedInline):
    model = Sijainti
    extra = 0


@admin.register(Asema)
class AsemaAdmin(admin.ModelAdmin):
    list_display = ("tunnus", "kutsut", "harjoitus", "tyyppi", "vastaava")
    list_filter = ("harjoitus", "tyyppi")
    search_fields = ("tunnus", "kutsut")
    filter_horizontal = ("operaattorit",)
    inlines = [SijaintiInline]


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
    inlines = [AsemaInline]
