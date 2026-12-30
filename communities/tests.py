from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import Tag, User
from ranking.services import update_community_embedding
from .models import Community, CommunityMember


class CommunityViewTests(TestCase):

    def setUp(self):
        self.anna = User.objects.create_user(email="anna@example.com", name="Anna")
        self.ben = User.objects.create_user(email="ben@example.com", name="Ben")
        self.community = Community.objects.create(name="Bouldering", description="Climbing", created_by=self.anna, usual_location="West")
        CommunityMember.objects.create(
            community=self.community,
            user=self.anna,
            role=CommunityMember.Role.ADMIN,
            status=CommunityMember.Status.ACCEPTED
        )

    def test_create_makes_creator_admin(self):
        self.client.force_login(self.ben)
        response = self.client.post(reverse("communities:create"), {
            "name": "Jazz", "description": "Jam sessions", "usual_location": "West",
            "tags": [Tag.objects.get(name="Music & concerts").pk],
        })

        community = Community.objects.get(name="Jazz")
        self.assertRedirects(response, reverse("communities:detail", args=[community.pk]))
        self.assertEqual(community.created_by, self.ben)
        self.assertTrue(community.is_admin(self.ben))
        self.assertEqual(community.join_mode, "open")

    def test_rejoin_reuses_left_but_not_removed(self):
        self.client.force_login(self.ben)
        row = self.community.members.create(user=self.ben, status="removed")
        url = reverse("communities:join", args=[self.community.pk])
        self.client.post(url)
        row.refresh_from_db()
        self.assertEqual(row.status, "removed")
        row.status = "left"
        row.save()
        self.client.post(url)
        row.refresh_from_db()
        self.assertEqual(row.status, "accepted")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.community.members.create(user=self.ben)

    def test_ask_refuses_direct_join(self):
        self.community.join_mode = "ask"
        self.community.save()
        self.client.force_login(self.ben)
        self.client.post(reverse("communities:join", args=[self.community.pk]))
        self.assertFalse(self.community.members.filter(user=self.ben).exists())

    def test_create_requires_login(self):
        response = self.client.get(reverse("communities:create"))
        self.assertEqual(response.status_code, 302)

    def test_join_adds_accepted_member(self):
        self.client.force_login(self.ben)
        self.client.post(reverse("communities:join", args=[self.community.pk]))
        self.assertTrue(self.community.has_member(self.ben))

    def test_join_twice_keeps_one_membership(self):
        self.client.force_login(self.ben)
        self.client.post(reverse("communities:join", args=[self.community.pk]))
        self.client.post(reverse("communities:join", args=[self.community.pk]))
        self.assertEqual(CommunityMember.objects.filter(community=self.community, user=self.ben).count(), 1)

    def test_cannot_join_full_community(self):
        self.community.max_members = 1
        self.community.save()
        self.client.force_login(self.ben)
        self.client.post(reverse("communities:join", args=[self.community.pk]))
        self.assertFalse(self.community.has_member(self.ben))

    def test_list_filters_by_tag(self):
        self.client.force_login(self.ben)
        sport = Tag.objects.create(name="sport", type="sport")
        self.community.tags.add(sport)
        Community.objects.create(name="Book club", description="Reading", created_by=self.anna, usual_location="West")
        for community in Community.objects.all():
            update_community_embedding(community)

        response = self.client.get(reverse("communities:list"), {"tag": "sport"})
        self.assertContains(response, "Bouldering")
        self.assertNotContains(response, "Book club")

    def test_detail_shows_members(self):
        self.client.force_login(self.ben)
        response = self.client.get(reverse("communities:detail", args=[self.community.pk]))
        self.assertContains(response, "Anna")
