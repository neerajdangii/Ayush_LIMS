from django.db import migrations, models


def fill_serials(apps, schema_editor):
    for model_name in ["CustomerMaster", "SubmitterMaster", "ManufacturerMaster", "SampleNameMaster", "TestMaster", "ProtocolMaster", "UOMMaster"]:
        model = apps.get_model("bookings", model_name)
        for number, obj in enumerate(model.objects.order_by("pk"), 1):
            obj.serial_no = f"{number:04d}"
            obj.save(update_fields=["serial_no"])


class Migration(migrations.Migration):
    dependencies = [("bookings", "0011_booking_customer_sr_no")]
    operations = [
        migrations.AddField(model_name=model, name="serial_no", field=models.CharField(blank=True, editable=False, max_length=4, null=True, unique=True))
        for model in ["customermaster", "submittermaster", "manufacturermaster", "samplenamemaster", "testmaster", "protocolmaster", "uommaster"]
    ] + [migrations.RunPython(fill_serials, migrations.RunPython.noop)]
