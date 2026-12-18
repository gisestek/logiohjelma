from django.contrib import admin

from .models import Asematapahtuma, Energiakirjaus, Hatailmoitus, Kuuluvuusmittaus, Operaattorimerkinta

for malli in (Energiakirjaus, Kuuluvuusmittaus, Hatailmoitus, Asematapahtuma, Operaattorimerkinta):
    admin.site.register(malli, list_filter=("harjoitus",))
