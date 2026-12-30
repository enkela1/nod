from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from unittest.mock import patch
from django.urls import reverse

from .models import Tag, TagLimit, TagType, User
from communities.models import Community
from friends.models import Friendship
from reports.models import Report
from ranking.services import build_user_text


class AccountTests(TestCase):
    def test_email_login(self):
        user = User.objects.create_user(email="Lena@EXAMPLE.com", password="secret", name="Lena")
        self.assertEqual(user.email, "lena@example.com")
        self.assertEqual(str(user), "Lena")
        response = self.client.post(reverse("accounts:login"), {"email": "LENA@example.com", "password": "secret"})
        self.assertRedirects(response, reverse("activities:list"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="lENA@example.com", name="Duplicate")

    def test_email_admin(self):
        admin = User.objects.create_superuser(email="ADMIN@example.com", name="Admin", password="secret")
        self.assertTrue(admin.is_staff and admin.is_superuser)
        self.client.force_login(admin)
        for url in (reverse("admin:accounts_user_add"), reverse("admin:accounts_user_change", args=[admin.pk])):
            response = self.client.get(url)
            self.assertContains(response, 'name="email"')
            self.assertNotContains(response, 'name="username"')

    def test_friendship_unique_both_directions_and_no_self(self):
        a = User.objects.create_user(email="a@example.com", name="A")
        b = User.objects.create_user(email="b@example.com", name="B")
        Friendship.objects.create(from_user=a, to_user=b)
        for sender, recipient in [(a, b), (b, a), (a, a)]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                Friendship.objects.create(from_user=sender, to_user=recipient)

    def test_report_reason_matches_target_and_other_requires_comment(self):
        report = Report(target_type="activity", target_id=1, reason="unsafe_activity")
        report.full_clean()
        report.target_type = "user"
        with self.assertRaises(ValidationError):
            report.full_clean()
        report.reason = "other"
        with self.assertRaises(ValidationError):
            report.full_clean()
        report.comment = "Details"
        report.full_clean()


class ProfileTests(TestCase):
    def test_profile_requires_login(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_profile_shows_description_and_only_own_created_communities(self):
        leo = User.objects.create_user(
            email="leo@example.com", name="Leo", bio="Coffee and good company.",
        )
        leo.profile_answers.create(prompt="sunday", answer="A walk by the river.")
        leo.profile_answers.create(prompt="looking_for", answer="New friends in town.")
        other = User.objects.create_user(name="Other", email="other@example.com")
        community = Community.objects.create(name="Leo's coffee club", created_by=leo, description="Meet for coffee.", usual_location="East")
        Community.objects.create(name="Someone else's club", created_by=other, description="Another community.", usual_location="West")
        self.client.force_login(leo)

        response = self.client.get(reverse("accounts:profile"))

        self.assertContains(response, leo.bio)
        self.assertContains(response, "A walk by the river.")
        self.assertContains(response, "New friends in town.")
        self.assertContains(response, reverse("communities:detail", args=[community.pk]))
        self.assertQuerySetEqual(response.context["created_communities"], [community])
        self.assertNotContains(response, "Someone else")

    def test_profile_handles_missing_description_and_communities(self):
        user = User.objects.create_user(name="New", email="new@example.com")
        self.client.force_login(user)

        response = self.client.get(reverse("accounts:profile"))

        self.assertContains(response, "You haven't added a profile description yet.")
        self.assertContains(response, "You haven't created any communities yet.")


class AboutYouTests(TestCase):

    def setUp(self):
        self.anna = User.objects.create_user(
            email="anna@example.com", password="pw", name="Anna", onboarding_progress="2",
        )
        self.client.force_login(self.anna)

    def tags(self, tag_type, count):
        return [tag.pk for tag in Tag.objects.filter(type=tag_type)[:count]]

    def post_about(self, city_context=1, interest=1, personality_trait=1):
        return self.client.post(reverse("accounts:onboarding_about"), {
            "city_context": self.tags(TagType.CITY_CONTEXT, city_context),
            "interest": self.tags(TagType.INTEREST, interest),
            "personality_trait": self.tags(TagType.PERSONALITY_TRAIT, personality_trait),
            "min_age_pref": 22, "max_age_pref": 30,
        })


    @patch("accounts.views.update_user_embedding")
    def test_at_least_one_answer_and_unique_prompt(self, update):
        url = reverse("accounts:onboarding_questions")
        self.assertContains(self.client.post(url, {"sunday": "  "}), "Answer at least one")
        update.assert_not_called()
        self.assertRedirects(self.client.post(url, {"sunday": "Walking"}), reverse("accounts:onboarding_complete"))
        self.client.post(url, {"sunday": "Running", "teach_me": "Chess"})
        self.assertEqual(self.anna.profile_answers.count(), 2)
        self.assertIn("Chess", build_user_text(self.anna))
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.anna.profile_answers.create(prompt="sunday", answer="Duplicate")

    def test_shows_only_onboarding_tags(self):
        response = self.client.get(reverse("accounts:onboarding_about"))
        self.assertEqual(Tag.objects.filter(type="language").count(), 22)
        self.assertEqual(TagLimit.objects.get(type="language").max_choices, 10)
        self.assertNotContains(response, "Vietnamese")
        self.assertContains(response, "Studying here")
        self.assertContains(response, "Gym &amp; fitness")
        self.assertContains(response, "Deep talker")

    def test_interests_are_grouped_by_category(self):
        response = self.client.get(reverse("accounts:onboarding_about"))
        self.assertContains(response, '<legend class="tag-category-title">Sports</legend>', html=True)
        self.assertContains(response, '<legend class="tag-category-title">Food &amp; drinks</legend>', html=True)

    def test_shows_limits_from_the_database(self):
        response = self.client.get(reverse("accounts:onboarding_about"))
        self.assertContains(response, "Pick up to 7.")
        self.assertContains(response, "Pick up to 5.")
        self.assertContains(response, "Pick as many as you like.")

    def test_chips_know_their_limit(self):
        response = self.client.get(reverse("accounts:onboarding_about"))
        self.assertContains(response, 'id="id_interest" data-max-choices="7"')
        self.assertContains(response, 'id="id_personality_trait" data-max-choices="5"')
        self.assertNotContains(response, 'id="id_city_context" data-max-choices')

    # saving

    def test_saves_tags(self):
        response = self.post_about(city_context=2, interest=7, personality_trait=5)
        self.assertRedirects(response, reverse("accounts:onboarding_questions"))
        self.assertEqual(self.anna.tags.count(), 2 + 7 + 5)

    def test_no_limit_for_what_brings_you_here(self):
        self.post_about(city_context=Tag.objects.filter(type=TagType.CITY_CONTEXT).count())
        self.assertEqual(self.anna.tags.filter(type=TagType.CITY_CONTEXT).count(), 11)

    def test_cannot_pick_more_interests_than_the_limit(self):
        response = self.post_about(interest=8)
        self.assertContains(response, "You can pick up to 7.")
        self.assertFalse(self.anna.tags.exists())

    def test_cannot_pick_more_personality_traits_than_the_limit(self):
        response = self.post_about(personality_trait=6)
        self.assertContains(response, "You can pick up to 5.")
        self.assertFalse(self.anna.tags.exists())

    def test_limit_can_be_changed_in_the_database(self):
        TagLimit.objects.filter(type=TagType.INTEREST).update(max_choices=2)
        response = self.post_about(interest=3)
        self.assertContains(response, "You can pick up to 2.")

    def test_saving_again_replaces_the_old_tags(self):
        self.post_about(interest=7)
        self.post_about(interest=1)
        self.assertEqual(self.anna.tags.filter(type=TagType.INTEREST).count(), 1)
