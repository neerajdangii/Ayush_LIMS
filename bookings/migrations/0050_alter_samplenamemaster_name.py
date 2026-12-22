from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0049_invoiceprinttemplatemaster_header_content"),
    ]

    operations = [
        migrations.AlterField(
            model_name="samplenamemaster",
            name="name",
            field=models.CharField(max_length=255),
        ),
    ]
