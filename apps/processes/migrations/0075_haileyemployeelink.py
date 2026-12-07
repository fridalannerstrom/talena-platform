import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0025_companyhaileyintegration_webhook_token"),
        ("processes", "0074_testprocess_deadlines"),
    ]

    operations = [
        migrations.CreateModel(
            name="HaileyEmployeeLink",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("employee_id", models.CharField(max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("candidate", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="hailey_links", to="processes.candidate")),
                ("integration", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="employee_links", to="accounts.companyhaileyintegration")),
            ],
        ),
        migrations.AddConstraint(
            model_name="haileyemployeelink",
            constraint=models.UniqueConstraint(fields=("integration", "employee_id"), name="uniq_hailey_employee_per_integration"),
        ),
    ]
