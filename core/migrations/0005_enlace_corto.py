from django.db import migrations, models

import core.models.sorteo.participante


def dar_claves(apps, schema_editor):
    """Una clave distinta para cada persona que ya existia."""
    Participante = apps.get_model("core", "Participante")
    for participante in Participante.objects.filter(clave=None).iterator():
        participante.clave = core.models.sorteo.participante.nueva_clave()
        participante.save(update_fields=["clave"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0004_aviso_creado"),
    ]

    operations = [
        migrations.AddField(
            model_name="participante",
            name="clave",
            field=models.CharField(max_length=12, null=True),
        ),
        migrations.RunPython(dar_claves, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="participante",
            name="clave",
            field=models.CharField(
                default=core.models.sorteo.participante.nueva_clave,
                max_length=12, unique=True),
        ),
    ]
