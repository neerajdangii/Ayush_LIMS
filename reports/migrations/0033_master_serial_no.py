from django.db import migrations, models


def fill_serials(apps, schema_editor):
    for model_name in ["ReportRemark", "ReportTemplate", "TDSDocumentTemplate"]:
        model = apps.get_model("reports", model_name)
        for number, obj in enumerate(model.objects.order_by("pk"), 1):
            obj.serial_no = f"{number:04d}"
            obj.save(update_fields=["serial_no"])


class Migration(migrations.Migration):
    dependencies = [("reports", "0032_tdsdocumenttemplate_sample_name")]
    operations = [
        migrations.AddField(model_name=model, name="serial_no", field=models.CharField(blank=True, editable=False, max_length=4, null=True, unique=True))
        for model in ["reportremark", "reporttemplate", "tdsdocumenttemplate"]
    ] + [migrations.RunPython(fill_serials, migrations.RunPython.noop)]
