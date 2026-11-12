"""
Crea il gruppo "Operatori" con i permessi minimi per lavorare sui ricoveri.
Gli operatori possono vedere, creare e modificare ricoveri e trattamenti,
ma NON cancellarli e NON modificare specie, centri o utenti.
"""
from django.contrib.auth.management import create_permissions
from django.db import migrations

PERMESSI_OPERATORI = [
    "view_ricovero", "add_ricovero", "change_ricovero",
    "view_trattamento", "add_trattamento", "change_trattamento",
    "view_specie", "view_centroriabilitazione",
]


def crea_gruppo(apps, schema_editor):
    # Assicura che i permessi esistano già (normalmente vengono creati dopo le migrazioni).
    for config in apps.get_app_configs():
        config.models_module = True
        create_permissions(config, apps=apps, verbosity=0)
        config.models_module = None

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    gruppo, _ = Group.objects.get_or_create(name="Operatori")
    gruppo.permissions.set(
        Permission.objects.filter(content_type__app_label="core", codename__in=PERMESSI_OPERATORI)
    )


def elimina_gruppo(apps, schema_editor):
    apps.get_model("auth", "Group").objects.filter(name="Operatori").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(crea_gruppo, elimina_gruppo)]
