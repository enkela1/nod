from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class OnboardingTests(TestCase):
    signup_data = {
        "name": "Alex Example",
        "username": "alex",
        "birthdate_year": date.today().year - 25,
        "birthdate_month": 1,
        "birthdate_day": 15,
        "email": "alex@example.com",
        "password": "example-test-password",
        "agree_to_terms": "on",
    }

    def test_signup_and_details(self):
        signup = reverse("accounts:signup")
        details = reverse("accounts:onboarding_details")
        about = reverse("accounts:onboarding_about")
        self.assertEqual(self.client.get(signup).status_code, 200)
        self.assertRedirects(self.client.get(details), f"{signup}?next={details}")
        self.assertRedirects(self.client.post(signup, self.signup_data), details)

        user = get_user_model().objects.get(username="alex")
        self.assertEqual(user.birthdate, date(self.signup_data["birthdate_year"], 1, 15))
        self.assertEqual(user.onboarding_progress, "1")

        invalid = self.client.post(details, {"gender": "non_binary", "phone_number": "abc"})
        self.assertIn("phone_number", invalid.context["form"].errors)
        user.refresh_from_db()
        self.assertEqual(user.onboarding_progress, "1")

        response = self.client.post(details, {
            "gender": "non_binary",
            "phone_number": "123456789",
            "instagram": "alex_example",
        })
        self.assertRedirects(response, about)
        user.refresh_from_db()
        self.assertEqual(user.onboarding_progress, "2")
        self.assertEqual(user.gender, "non_binary")
        self.assertEqual(user.phone_number, "123456789")
        self.assertEqual(user.instagram, "alex_example")

    def test_duplicate_signup_shows_field_errors(self):
        User = get_user_model()
        User.objects.create_user(username="alex", email="alex@example.com")

        response = self.client.post(reverse("accounts:signup"), {
            **self.signup_data,
            "email": "alex@EXAMPLE.COM",
        })

        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "username", "This username is already in use.")
        self.assertFormError(response.context["form"], "email", "This email address is already in use.")
        self.assertEqual(User.objects.count(), 1)
