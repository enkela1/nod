from django.core.validators import MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0008_user_looking_for_text_user_max_age_pref_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="onboarding_progress",
            field=models.CharField(
                choices=[
                    ("0", "sign up"),
                    ("1", "detail"),
                    ("2", "about"),
                    ("3", "quick questions"),
                    ("4", "complete"),
                ],
                default="0",
                max_length=30,
            ),
        ),
        migrations.AlterField(
            model_name="user",
            name="min_age_pref",
            field=models.IntegerField(default=22, validators=[MinValueValidator(18)]),
        ),
        migrations.AlterField(
            model_name="user",
            name="max_age_pref",
            field=models.IntegerField(default=30, validators=[MinValueValidator(18)]),
        ),
    ]
