"""Seed the baseline commission ratio (department 10% / farmer 90%, §7).

This must exist before any order can be recorded to the ledger, since every
LedgerEntry references the ratio that was effective at the order's time. It is
the system default (set_by = NULL); every later change is an effective-dated row
created by the Primary Controller.
"""

from datetime import datetime, timezone

from django.conf import settings
from django.db import migrations

# A fixed early instant so this ratio is effective for any conceivable order.
EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)


def seed_default_ratio(apps, schema_editor):
    CommissionRatio = apps.get_model("ledger", "CommissionRatio")
    if not CommissionRatio.objects.exists():
        CommissionRatio.objects.create(
            department_pct=settings.DEFAULT_DEPARTMENT_PCT,
            farmer_pct=settings.DEFAULT_FARMER_PCT,
            effective_from=EPOCH,
            set_by=None,
        )


def unseed(apps, schema_editor):
    CommissionRatio = apps.get_model("ledger", "CommissionRatio")
    CommissionRatio.objects.filter(set_by__isnull=True, effective_from=EPOCH).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0002_alter_commissionratio_set_by"),
    ]

    operations = [
        migrations.RunPython(seed_default_ratio, unseed),
    ]
