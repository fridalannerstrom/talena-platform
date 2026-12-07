import uuid

from django.db import migrations, models


def populate_webhook_tokens(apps, schema_editor):
    Integration = apps.get_model("accounts", "CompanyHaileyIntegration")
    for integration in Integration.objects.filter(webhook_token__isnull=True).iterator():
        integration.webhook_token = uuid.uuid4()
        integration.save(update_fields=["webhook_token"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0024_companyhaileyintegration_enablement"),
    ]

    operations = [
        migrations.AddField(
            model_name="companyhaileyintegration",
            name="webhook_token",
            field=models.UUIDField(blank=True, null=True),
        ),
        migrations.RunPython(populate_webhook_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="companyhaileyintegration",
            name="webhook_token",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
