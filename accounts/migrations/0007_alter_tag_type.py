from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_user_instagram_user_linkedin_user_phone_number"),
    ]

    operations = [
        migrations.AlterField(
            model_name="tag",
            name="type",
            field=models.CharField(
                choices=[
                    ("city_context", "City context"),
                    ("interest", "Interest"),
                    ("personality_trait", "Personality trait"),
                ],
                max_length=20,
            ),
        ),
    ]
