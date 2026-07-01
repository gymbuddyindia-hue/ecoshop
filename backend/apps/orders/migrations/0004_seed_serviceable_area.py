"""Seed an initial serviceable pincode so checkout works out of the box.

These are starting examples for the Makkaraparamba area; the department manages
the real list from the dashboard (Delivery areas). Confirm the actual pincodes
with the panchayat before going live.
"""

from django.db import migrations

AREAS = [
    {"pincode": "676301", "place_name": "Makkaraparamba (example)"},
    {"pincode": "676509", "place_name": "Makkaraparamba (example)"},
]


def seed(apps, schema_editor):
    ServiceableArea = apps.get_model("orders", "ServiceableArea")
    for area in AREAS:
        ServiceableArea.objects.update_or_create(
            pincode=area["pincode"], defaults={"place_name": area["place_name"]}
        )


def unseed(apps, schema_editor):
    ServiceableArea = apps.get_model("orders", "ServiceableArea")
    ServiceableArea.objects.filter(pincode__in=[a["pincode"] for a in AREAS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0003_serviceablearea"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
