"""Seed the four fixed sections (blueprint §2).

Farmers may list in three of them; Inputs / Micro-Nutrients is department-only.
Malayalam names are placeholders to be confirmed with the department.
"""

from django.db import migrations

SECTIONS = [
    {
        "slug": "fruits-vegetables",
        "name_en": "Fruits and Vegetables",
        "name_ml": "പഴങ്ങളും പച്ചക്കറികളും",
        "farmer_allowed": True,
        "order_index": 1,
    },
    {
        "slug": "value-added",
        "name_en": "Value Added Products",
        "name_ml": "മൂല്യവർധിത ഉൽപ്പന്നങ്ങൾ",
        "farmer_allowed": True,
        "order_index": 2,
    },
    {
        "slug": "others",
        "name_en": "Others",
        "name_ml": "മറ്റുള്ളവ",
        "farmer_allowed": True,
        "order_index": 3,
    },
    {
        "slug": "inputs-micronutrients",
        "name_en": "Inputs / Micro-Nutrients",
        "name_ml": "ഇൻപുട്ടുകൾ / സൂക്ഷ്മ പോഷകങ്ങൾ",
        "farmer_allowed": False,
        "order_index": 4,
    },
]


def seed_sections(apps, schema_editor):
    Section = apps.get_model("catalogue", "Section")
    for data in SECTIONS:
        Section.objects.update_or_create(slug=data["slug"], defaults=data)


def unseed_sections(apps, schema_editor):
    Section = apps.get_model("catalogue", "Section")
    Section.objects.filter(slug__in=[s["slug"] for s in SECTIONS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("catalogue", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_sections, unseed_sections),
    ]
