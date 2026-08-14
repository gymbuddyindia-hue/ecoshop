from django.db import migrations

# Numbers the department uses to try the app out rather than to buy produce.
# Their orders are recorded as tests and stay out of every money report. Applied
# here so the exclusion is in place the moment this deploys, rather than waiting
# for someone to remember the switch on the Customers page.
TEST_ACCOUNT_PHONES = ["9562876025"]


def flag_test_accounts(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(phone__in=TEST_ACCOUNT_PHONES).update(is_test_account=True)


def unflag_test_accounts(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(phone__in=TEST_ACCOUNT_PHONES).update(is_test_account=False)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_user_is_test_account"),
    ]

    operations = [
        migrations.RunPython(flag_test_accounts, unflag_test_accounts),
    ]
