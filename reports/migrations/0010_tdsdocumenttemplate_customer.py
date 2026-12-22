from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0050_alter_samplenamemaster_name"),
        ("reports", "0009_tdsdocumenttemplate"),
    ]

    operations = [
        migrations.AddField(
            model_name="tdsdocumenttemplate",
            name="customer",
            field=models.ForeignKey(
                blank=True,
                help_text="For ADS only. Leave blank to make this master available to all parties.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="tds_document_templates",
                to="bookings.customermaster",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="tdsdocumenttemplate",
            unique_together={("document_type", "name", "test", "customer")},
        ),
    ]
