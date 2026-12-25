from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("reports", "0031_merge_20261222_1453")]

    operations = [
        migrations.AddField(
            model_name="tdsdocumenttemplate",
            name="sample_name",
            field=models.ForeignKey(
                blank=True,
                help_text="For ADS only. Leave blank to make this master available for all products.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="tds_document_templates",
                to="bookings.samplenamemaster",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="tdsdocumenttemplate",
            unique_together={("document_type", "name", "test", "customer", "sample_name")},
        ),
    ]
