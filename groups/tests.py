from django.test import TestCase
from django.urls import reverse

from accounts.models import Tag, User
from .models import Group, GroupMember


class GroupViewTests(TestCase):

    def setUp(self):
        self.anna = User.objects.create_user(username="anna", email="anna@example.com", password="pw", name="Anna")
        self.ben = User.objects.create_user(username="ben", email="ben@example.com", password="pw", name="Ben")
        self.group = Group.objects.create(name="Bouldering", description="Climbing", created_by=self.anna)
        GroupMember.objects.create(
            group=self.group,
            user=self.anna,
            role=GroupMember.Role.ADMIN,
            status=GroupMember.Status.ACCEPTED
        )

    def test_create_makes_creator_admin(self):
        self.client.force_login(self.ben)
        response = self.client.post(reverse("groups:create"), {"name": "Jazz", "description": "Jam sessions"})

        group = Group.objects.get(name="Jazz")
        self.assertRedirects(response, reverse("groups:detail", args=[group.pk]))
        self.assertEqual(group.created_by, self.ben)
        self.assertTrue(group.is_admin(self.ben))

    def test_create_requires_login(self):
        response = self.client.get(reverse("groups:create"))
        self.assertEqual(response.status_code, 302)

    def test_join_adds_accepted_member(self):
        self.client.force_login(self.ben)
        self.client.post(reverse("groups:join", args=[self.group.pk]))
        self.assertTrue(self.group.has_member(self.ben))

    def test_join_twice_keeps_one_membership(self):
        self.client.force_login(self.ben)
        self.client.post(reverse("groups:join", args=[self.group.pk]))
        self.client.post(reverse("groups:join", args=[self.group.pk]))
        self.assertEqual(GroupMember.objects.filter(group=self.group, user=self.ben).count(), 1)

    def test_cannot_join_full_group(self):
        self.group.max_members = 1
        self.group.save()
        self.client.force_login(self.ben)
        self.client.post(reverse("groups:join", args=[self.group.pk]))
        self.assertFalse(self.group.has_member(self.ben))

    def test_list_filters_by_tag(self):
        sport = Tag.objects.create(name="sport", type="sport")
        self.group.tags.add(sport)
        Group.objects.create(name="Book club", description="Reading", created_by=self.anna)

        response = self.client.get(reverse("groups:list"), {"tag": "sport"})
        self.assertContains(response, "Bouldering")
        self.assertNotContains(response, "Book club")

    def test_detail_shows_members(self):
        response = self.client.get(reverse("groups:detail", args=[self.group.pk]))
        self.assertContains(response, "Anna")
