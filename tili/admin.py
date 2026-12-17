from django.contrib import admin

from .models import Kirjautumisyritys


@admin.register(Kirjautumisyritys)
class KirjautumisyritysAdmin(admin.ModelAdmin):
    list_display = ("aika", "tunnus", "ip", "onnistui")
    list_filter = ("onnistui",)
    search_fields = ("tunnus", "ip")
    readonly_fields = ("aika", "tunnus", "ip", "onnistui")
