from django.db import models
from django.contrib.auth.models import AbstractUser

ONBOARDING_PROGRESS = [
    ("0", "sign up"), 
    ("1", "detail"), 
    ("2", "about"),
    ("3", "quick questions")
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


class Tag(models.Model): 
    name = models.CharField(max_length=40, unique=True)
    type = models.CharField(max_length=20, choices=TagType.choices)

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
