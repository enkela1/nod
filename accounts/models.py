from django.db import models
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.base_user import BaseUserManager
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
    LANGUAGE = "language", "Language"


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

class UserManager(BaseUserManager):
    @classmethod
    def normalize_email(cls, email):
        return super().normalize_email(email).lower()

    def get_by_natural_key(self, email):
        return self.get(email=self.normalize_email(email))

    def create_user(self, email, password=None, **extra_fields):
        if not email or not email.strip():
            raise ValueError("An email is required.")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        for flag in ("is_staff", "is_superuser"):
            if extra_fields.setdefault(flag, True) is not True:
                raise ValueError(f"Superuser requires {flag}=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]
    objects = UserManager()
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
    photo = models.ImageField(upload_to="profiles/", blank=True)
    city = models.CharField(max_length=80, blank=True)
    search_area = models.CharField(max_length=100, blank=True)
    search_lat = models.FloatField(null=True, blank=True)
    search_lng = models.FloatField(null=True, blank=True)
    search_radius_km = models.PositiveSmallIntegerField(default=10)

    def save(self, *args, **kwargs):
        self.email = UserManager.normalize_email(self.email)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


PROMPTS = [
    ("About me", [
        ("sunday", "A perfect Sunday is…"),
        ("looking_for", "I'm looking for people to…"),
        ("get_along", "You'll get along with me if…"),
        ("geek_out", "I geek out on…"),
        ("random_fact", "A random fact I love is…"),
    ]),
    ("City life", [
        ("discovered", "Since moving here, I've discovered…"),
        ("miss_home", "The thing I miss most from home is…"),
        ("favourite_spot", "My favourite spot in the city is…"),
    ]),
    ("Let's meet", [
        ("teach_me", "Teach me something about…"),
        ("meet_if", "Let's meet if you also…"),
        ("free_evening", "My go-to plan for a free evening is…"),
        ("always_wanted", "I've always wanted to try…"),
    ]),
]


class ProfileAnswer(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="profile_answers")
    prompt = models.CharField(max_length=30, choices=PROMPTS)
    answer = models.CharField(max_length=200)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "prompt"], name="unique_profile_answer")]
        ordering = ["id"]
