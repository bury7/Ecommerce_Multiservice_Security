from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="DemoPayment",
            fields=[
                ("reference", models.UUIDField(primary_key=True, serialize=False)),
                ("external_id", models.CharField(max_length=100)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=15)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("created", "Created"),
                            ("failed", "Declined"),
                            ("paid", "Paid"),
                            ("expired", "Expired"),
                        ],
                        default="created",
                        max_length=10,
                    ),
                ),
            ],
        ),
    ]
