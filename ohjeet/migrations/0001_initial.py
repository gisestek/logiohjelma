import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def luo_oletukset(apps, schema_editor):
    from ohjeet.oletussisalto import SIVUT

    Ohjesivu = apps.get_model("ohjeet", "Ohjesivu")
    for tunnus, otsikko, jarjestys, sisalto in SIVUT:
        Ohjesivu.objects.get_or_create(
            tunnus=tunnus, defaults={"otsikko": otsikko, "jarjestys": jarjestys, "sisalto": sisalto.strip()}
        )


class Migration(migrations.Migration):
    initial = True

    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Ohjesivu",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tunnus", models.SlugField(unique=True)),
                ("otsikko", models.CharField(max_length=200)),
                ("sisalto", models.TextField(help_text="Muotoilu: # Otsikko, ## Alaotsikko, - luettelo, 1. numeroitu, **lihavointi**, [linkki](/osoite/). Otsikkoon saa ankkurin: ## Otsikko {#ankkuri}")),
                ("jarjestys", models.PositiveIntegerField(default=0)),
                ("muokattu", models.DateTimeField(auto_now=True)),
                ("muokkaaja", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "ohjesivu", "verbose_name_plural": "ohjesivut", "ordering": ["jarjestys", "otsikko"]},
        ),
        migrations.RunPython(luo_oletukset, migrations.RunPython.noop),
    ]
