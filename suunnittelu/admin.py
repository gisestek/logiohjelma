from django.contrib import admin

from .models import Viestiikkuna, Viestisuunnitelma


class IkkunaRivit(admin.TabularInline):
    model = Viestiikkuna
    extra = 0


@admin.register(Viestisuunnitelma)
class SuunnitelmaAdmin(admin.ModelAdmin):
    list_display = ("nimi", "harjoitus", "alku", "loppu", "muokattu")
    list_filter = ("harjoitus",)
    inlines = [IkkunaRivit]
