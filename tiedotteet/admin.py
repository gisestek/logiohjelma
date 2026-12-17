from django.contrib import admin

from .models import Kuittaus, Tiedote


class KuittausInline(admin.TabularInline):
    model = Kuittaus
    extra = 0
    readonly_fields = ("kayttaja", "aika")


@admin.register(Tiedote)
class TiedoteAdmin(admin.ModelAdmin):
    list_display = ("luotu", "otsikko", "harjoitus", "lahettaja", "kiireellinen")
    list_filter = ("harjoitus", "kiireellinen")
    filter_horizontal = ("asemat",)
    inlines = [KuittausInline]
