from django.db import migrations


def lisaa_puuttuvat(apps, schema_editor):
    from ohjeet.oletussisalto import SIVUT

    Ohjesivu = apps.get_model("ohjeet", "Ohjesivu")
    for tunnus, otsikko, jarjestys, sisalto in SIVUT:
        Ohjesivu.objects.get_or_create(
            tunnus=tunnus, defaults={"otsikko": otsikko, "jarjestys": jarjestys, "sisalto": sisalto.strip()}
        )


class Migration(migrations.Migration):
    dependencies = [("ohjeet", "0002_lomakeohje")]
    operations = [migrations.RunPython(lisaa_puuttuvat, migrations.RunPython.noop)]
