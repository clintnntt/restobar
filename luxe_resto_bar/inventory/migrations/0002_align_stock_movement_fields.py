import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def update_movement_types(apps, schema_editor):
    StockMovement = apps.get_model("inventory", "StockMovement")
    StockMovement.objects.filter(movement_type="Stock-In").update(movement_type="IN")
    StockMovement.objects.filter(movement_type="Stock-Out").update(movement_type="OUT")


def restore_movement_types(apps, schema_editor):
    StockMovement = apps.get_model("inventory", "StockMovement")
    StockMovement.objects.filter(movement_type="IN").update(movement_type="Stock-In")
    StockMovement.objects.filter(movement_type="OUT").update(movement_type="Stock-Out")


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(update_movement_types, restore_movement_types),
        migrations.RenameField(
            model_name="stockmovement",
            old_name="movement_date",
            new_name="date",
        ),
        migrations.RenameField(
            model_name="stockmovement",
            old_name="remarks",
            new_name="reason",
        ),
        migrations.AlterField(
            model_name="stockmovement",
            name="movement_type",
            field=models.CharField(
                choices=[
                    ("IN", "Stock In"),
                    ("OUT", "Stock Out"),
                    ("ADJUSTMENT", "Adjustment"),
                ],
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="stockmovement",
            name="quantity",
            field=models.IntegerField(),
        ),
        migrations.AlterField(
            model_name="stockmovement",
            name="user",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
