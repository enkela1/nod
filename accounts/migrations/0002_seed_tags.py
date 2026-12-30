from django.db import migrations

# Onboarding tags and languages for profiles.
# A data migration puts them into every database (yours, your teammates', the test database)
# when "python manage.py migrate" runs, so nobody has to type them into the admin.
# To change them later: add a new migration, don't edit this one (it has already run on other computers).

CITY_CONTEXT_TAGS = [
    "Studying here",
    "Studying remotely",
    "Exchange student",
    "Working remotely",
    "Working on site",
    "Expat",
    "Short stay",
    "Here for a few months",
    "Here for a couple of weeks",
    "Vacation",
    "Other",
]

# Interests are grouped into categories: category name -> its tags.
INTEREST_TAGS = {
    "Sports": ["Gym & fitness", "Running", "Yoga", "Hiking", "Climbing", "Cycling"],
    "Food & drinks": ["Cooking", "Eating out", "Coffee & brunch", "Bars"],
    "Culture": ["Music & concerts", "Art & museums", "Movies & theater", "Reading"],
    "Social": ["Language exchange", "Nightlife", "Board games", "Video games"],
}

PERSONALITY_TRAIT_TAGS = [
    "Outgoing",
    "Good listener",
    "Funny",
    "Energetic",
    "Positive",
    "Chill",
    "Spontaneous",
    "Organised",
    "Adventurous",
    "Curious",
    "Creative",
    "Thoughtful",
    "Deep talker",
    "Reflective",
    "Loyal",
    "Calm",
]

LANGUAGES = [
    "English", "German", "French", "Spanish", "Italian", "Portuguese", "Dutch", "Turkish",
    "Arabic", "Mandarin Chinese", "Hindi", "Japanese", "Korean", "Polish", "Russian", "Ukrainian",
    "Greek", "Romanian", "Albanian", "Norwegian", "Swedish", "Vietnamese",
]

# How many tags of each type a user can pick. None = no limit.
TAG_LIMITS = {
    "city_context": None,
    "interest": 7,
    "personality_trait": 5,
    "language": 10,
}


def add_tags(apps, schema_editor):
    Tag = apps.get_model("accounts", "Tag")
    TagCategory = apps.get_model("accounts", "TagCategory")
    TagLimit = apps.get_model("accounts", "TagLimit")

    # update_or_create instead of create: if a teammate already added e.g. "Running" by hand,
    # it is updated (type, category, order) instead of crashing on the unique name.
    for position, name in enumerate(CITY_CONTEXT_TAGS):
        Tag.objects.update_or_create(
            name=name, defaults={"type": "city_context", "category": None, "position": position},
        )

    for category_position, (category_name, tag_names) in enumerate(INTEREST_TAGS.items()):
        category, _ = TagCategory.objects.update_or_create(
            name=category_name, defaults={"type": "interest", "position": category_position},
        )
        for position, name in enumerate(tag_names):
            Tag.objects.update_or_create(
                name=name, defaults={"type": "interest", "category": category, "position": position},
            )

    for position, name in enumerate(PERSONALITY_TRAIT_TAGS):
        Tag.objects.update_or_create(
            name=name, defaults={"type": "personality_trait", "category": None, "position": position},
        )

    for position, name in enumerate(LANGUAGES):
        Tag.objects.update_or_create(
            name=name, defaults={"type": "language", "category": None, "position": position},
        )

    for tag_type, max_choices in TAG_LIMITS.items():
        TagLimit.objects.update_or_create(type=tag_type, defaults={"max_choices": max_choices})


def remove_tags(apps, schema_editor):
    # Used by "migrate accounts 0001" to undo this migration.
    Tag = apps.get_model("accounts", "Tag")
    TagCategory = apps.get_model("accounts", "TagCategory")
    TagLimit = apps.get_model("accounts", "TagLimit")

    names = CITY_CONTEXT_TAGS + PERSONALITY_TRAIT_TAGS + LANGUAGES
    for tag_names in INTEREST_TAGS.values():
        names += tag_names
    Tag.objects.filter(name__in=names).delete()
    TagCategory.objects.filter(name__in=INTEREST_TAGS).delete()
    TagLimit.objects.filter(type__in=TAG_LIMITS).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(add_tags, remove_tags),
    ]
