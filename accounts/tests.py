from django.test import TestCase
from django.urls import reverse

from .models import Tag, TagLimit, TagType, User
from communities.models import Community


class ProfileTests(TestCase):
    def test_profile_requires_login(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_profile_shows_description_and_only_own_created_communities(self):
        leo = User.objects.create_user(
            username="leo", email="leo@example.com", name="Leo",
            bio="Coffee and good company.", sunday_text="A walk by the river.",
            looking_for_text="New friends in town.",
        )
        other = User.objects.create_user(username="other", email="other@example.com")
        community = Community.objects.create(name="Leo's coffee club", created_by=leo, description="Meet for coffee.")
        Community.objects.create(name="Someone else's club", created_by=other, description="Another community.")
        self.client.force_login(leo)

        response = self.client.get(reverse("accounts:profile"))

        self.assertContains(response, leo.bio)
        self.assertContains(response, leo.sunday_text)
        self.assertContains(response, leo.looking_for_text)
        self.assertContains(response, reverse("communities:detail", args=[community.pk]))
        self.assertQuerySetEqual(response.context["created_communities"], [community])
        self.assertNotContains(response, "Someone else")

    def test_profile_handles_missing_description_and_communities(self):
        user = User.objects.create_user(username="new", email="new@example.com")
        self.client.force_login(user)

        response = self.client.get(reverse("accounts:profile"))

        self.assertContains(response, "You haven't added a profile description yet.")
        self.assertContains(response, "You haven't created any communities yet.")


class AboutYouTests(TestCase):

    def setUp(self):
        self.anna = User.objects.create_user(
            username="anna", email="anna@example.com", password="pw", name="Anna", onboarding_progress="2",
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


    def test_shows_tags_of_every_type(self):
        response = self.client.get(reverse("accounts:onboarding_about"))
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
