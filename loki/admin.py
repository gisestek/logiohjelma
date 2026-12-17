from django.contrib import admin

from .models import Tuonti, Yhteys, YhteysMuutos


@admin.register(Yhteys)
class YhteysAdmin(admin.ModelAdmin):
    list_display = ("aika_alku", "asema", "vasta_kutsu", "kaista", "lahetelaji", "tulos", "pari", "lahde")
    list_filter = ("harjoitus", "asema", "kaista", "lahetelaji", "tulos", "lahde")
    search_fields = ("vasta_kutsu", "oma_kutsu", "kommentti")
    raw_id_fields = ("pari",)
    date_hierarchy = "aika_alku"


@admin.register(YhteysMuutos)
class YhteysMuutosAdmin(admin.ModelAdmin):
    list_display = ("aika", "toiminto", "yhteys_nro", "kayttaja")
    list_filter = ("toiminto",)
    readonly_fields = ("aika", "toiminto", "yhteys", "yhteys_nro", "kayttaja", "tiedot")


@admin.register(Tuonti)
class TuontiAdmin(admin.ModelAdmin):
    list_display = ("luotu", "tiedostonimi", "asema", "kayttaja", "tila", "tallennettu_lkm")
    list_filter = ("tila", "muoto")
    exclude = ("rivit",)
