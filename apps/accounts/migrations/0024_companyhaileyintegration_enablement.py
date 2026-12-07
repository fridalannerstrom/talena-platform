from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0023_companyhaileyintegration"),
    ]

    operations = [
        migrations.AddField(
            model_name="companyhaileyintegration",
            name="is_enabled",
            field=models.BooleanField(
                default=False,
                help_text="Whether this company is allowed to configure and use Hailey.",
            ),
        ),
        migrations.AddField(
            model_name="companyhaileyintegration",
            name="responsible_member",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="responsible_integrations",
                to="accounts.companymember",
            ),
        ),
    ]
