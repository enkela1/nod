from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator

ONBOARDING_COMPLETE = "4"

ONBOARDING_PROGRESS = [
    ("0", "sign up"), 
    ("1", "detail"), 
    ("2", "about"),
    ("3", "quick questions"),
    (ONBOARDING_COMPLETE, "complete"),
]

class Gender(models.TextChoices):
    WOMAN = "woman", "Woman"
    MAN = "man", "Man"
    NON_BINARY = "non_binary", "Non-binary"
    PREFER_NOT_TO_SAY = "prefer_not_to_say", "Prefer not to say"

class TagType(models.TextChoices):
    CITY_CONTEXT = "city_context", "City context"
    INTEREST = "interest", "Interest"
    PERSONALITY_TRAIT = "personality_trait", "Personality trait"


class TagCategory(models.Model):
    name = models.CharField(max_length=40, unique=True)
    type = models.CharField(max_length=20, choices=TagType.choices)
    position = models.PositiveSmallIntegerField(default=0)  # lower numbers are shown first

    class Meta:
        ordering = ["position", "name"]
        verbose_name_plural = "tag categories"

    def __str__(self):
        return self.name


class TagLimit(models.Model):
    type = models.CharField(max_length=20, choices=TagType.choices, unique=True)
    max_choices = models.PositiveSmallIntegerField(null=True, blank=True)

    def __str__(self):
        limit = self.max_choices if self.max_choices is not None else "no limit"
        return f"{self.get_type_display()}: {limit}"


class Tag(models.Model):
    name = models.CharField(max_length=40, unique=True)
    type = models.CharField(max_length=20, choices=TagType.choices)
    category = models.ForeignKey(TagCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name="tags")
    position = models.PositiveSmallIntegerField(default=0)  # order inside the type / category

    class Meta:
        ordering = ["position", "name"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.category and self.category.type != self.type:
            raise ValidationError({"category": "The category must have the same type as the tag."})

class User(AbstractUser): 
    name = models.TextField(max_length=80)
    email = models.EmailField(unique=True)
    birthdate = models.DateField(null=True, blank=True)
    bio = models.TextField(max_length=300, blank=True)
    gender = models.CharField(max_length=20, choices=Gender.choices, default=Gender.PREFER_NOT_TO_SAY)
    tags = models.ManyToManyField(Tag, blank=True, related_name="users")
    onboarding_progress = models.CharField(max_length=30, choices=ONBOARDING_PROGRESS, default="0")
    phone_number = models.CharField(max_length=32, blank=True)
    instagram = models.CharField(max_length=30, blank=True)
    linkedin = models.CharField(max_length=255, blank=True)
    min_age_pref = models.IntegerField(default=22, validators=[MinValueValidator(18)])
    max_age_pref = models.IntegerField(default=30, validators=[MinValueValidator(18)])
    sunday_text = models.CharField(max_length=200, blank=True)
    looking_for_text = models.CharField(max_length=200, blank=True)
