from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0021_systemsetting_login_page_branding"),
    ]

    operations = [
        migrations.AddField(
            model_name="systemsetting",
            name="booking_default_type",
            field=models.CharField(
                choices=[("regulatory", "Regulatory"), ("general", "General")],
                default="regulatory",
                help_text="The selected type is preselected on new bookings. Both options remain available.",
                max_length=20,
                verbose_name="Default Booking Type",
            ),
        ),
    ]
