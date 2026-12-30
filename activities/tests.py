from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Tag, User
from communities.models import Community, CommunityMember
from ranking.services import update_activity_embedding
from .models import Activity, ActivityParticipant

Status = ActivityParticipant.Status


class ActivityTests(TestCase):

    def setUp(self):
        self.anna = User.objects.create_user(username="anna", email="anna@example.com", password="pw", name="Anna")
        self.lena = User.objects.create_user(username="lena", email="lena@example.com", password="pw", name="Lena")
        self.tom = User.objects.create_user(username="tom", email="tom@example.com", password="pw", name="Tom")
        self.run = Activity.objects.create(
            host=self.anna, title="Run with Anna", description="Easy 5 km along the Isar",
            starts_at=timezone.now() + timedelta(days=2), area="Maxvorstadt", capacity=3,
        )

    def ask(self, user, activity=None, note="Hi!"):
        self.client.force_login(user)
        return self.client.post(reverse("activities:ask_to_join", args=[(activity or self.run).pk]), {"note": note})

    # creating

    def test_create_sets_host(self):
        running = Tag.objects.get(name="Running")
        self.client.force_login(self.lena)
        response = self.client.post(reverse("activities:create"), {
            "title": "Coffee & German practice", "description": "Practise German over coffee",
            "starts_at": (timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "area": "Schwabing", "capacity": 4, "join_mode": "ask", "tags": [running.pk],
        })
        activity = Activity.objects.get(title="Coffee & German practice")
        self.assertRedirects(response, reverse("activities:detail", args=[activity.pk]))
        self.assertEqual(activity.host, self.lena)

    def test_cannot_create_in_the_past(self):
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:create"), {
            "title": "Too late", "description": "x",
            "starts_at": (timezone.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "area": "Schwabing", "capacity": 4, "join_mode": "ask",
        })
        self.assertFalse(Activity.objects.filter(title="Too late").exists())

    def test_category_only_offers_interest_tags(self):
        self.client.force_login(self.lena)
        response = self.client.get(reverse("activities:create"))
        self.assertContains(response, "Running")
        self.assertNotContains(response, "Working remotely")

    # ask to join

    def test_ask_to_join_creates_request(self):
        self.ask(self.lena)
        p = ActivityParticipant.objects.get(activity=self.run, user=self.lena)
        self.assertEqual(p.status, Status.REQUESTED)
        self.assertEqual(p.note, "Hi!")
        self.assertFalse(self.run.is_going(self.lena))

    def test_join_is_refused_for_ask_activities(self):
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:join", args=[self.run.pk]))
        self.assertFalse(self.run.is_going(self.lena))

    def test_host_accepts(self):
        self.ask(self.lena)
        p = ActivityParticipant.objects.get(user=self.lena)
        self.client.force_login(self.anna)
        self.client.post(reverse("activities:respond", args=[self.run.pk, p.pk]), {"decision": "accept"})
        self.assertTrue(self.run.is_going(self.lena))
        self.assertEqual(self.run.spots_left(), 1)

    def test_host_declines(self):
        self.ask(self.lena)
        p = ActivityParticipant.objects.get(user=self.lena)
        self.client.force_login(self.anna)
        self.client.post(reverse("activities:respond", args=[self.run.pk, p.pk]), {"decision": "decline"})
        p.refresh_from_db()
        self.assertEqual(p.status, Status.DECLINED)

    def test_only_host_can_respond(self):
        self.ask(self.lena)
        p = ActivityParticipant.objects.get(user=self.lena)
        self.client.force_login(self.tom)
        response = self.client.post(reverse("activities:respond", args=[self.run.pk, p.pk]), {"decision": "accept"})
        self.assertEqual(response.status_code, 403)

    def test_host_cannot_accept_when_full(self):
        self.run.capacity = 2
        self.run.save()
        self.ask(self.lena)
        self.ask(self.tom)
        self.client.force_login(self.anna)
        for p in ActivityParticipant.objects.all():
            self.client.post(reverse("activities:respond", args=[self.run.pk, p.pk]), {"decision": "accept"})
        self.assertEqual(self.run.accepted_participants().count(), 1)

    def test_cancel_request(self):
        self.ask(self.lena)
        self.client.post(reverse("activities:cancel_request", args=[self.run.pk]))
        self.assertFalse(ActivityParticipant.objects.filter(user=self.lena).exists())

    def test_host_cannot_ask_own_activity(self):
        self.ask(self.anna)
        self.assertFalse(ActivityParticipant.objects.exists())

    # join (open)

    def test_open_activity_joins_straight_away(self):
        self.run.join_mode = Activity.JoinMode.OPEN
        self.run.save()
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:join", args=[self.run.pk]))
        self.assertTrue(self.run.is_going(self.lena))

    def test_open_activity_first_come_first_served(self):
        self.run.join_mode = Activity.JoinMode.OPEN
        self.run.capacity = 2
        self.run.save()
        for user in [self.lena, self.tom]:
            self.client.force_login(user)
            self.client.post(reverse("activities:join", args=[self.run.pk]))
        self.assertTrue(self.run.is_going(self.lena))
        self.assertFalse(self.run.is_going(self.tom))

    def test_leave_frees_spot(self):
        self.run.join_mode = Activity.JoinMode.OPEN
        self.run.save()
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:join", args=[self.run.pk]))
        self.client.post(reverse("activities:leave", args=[self.run.pk]))
        self.assertFalse(self.run.is_going(self.lena))
        self.assertEqual(self.run.spots_left(), 2)

    def test_cannot_join_cancelled_activity(self):
        self.run.join_mode = Activity.JoinMode.OPEN
        self.run.status = Activity.Status.CANCELLED
        self.run.save()
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:join", args=[self.run.pk]))
        self.assertFalse(self.run.is_going(self.lena))

    def test_list_hides_past_and_cancelled(self):
        self.client.force_login(self.lena)
        Activity.objects.create(host=self.anna, title="Old run", description="x",
                                starts_at=timezone.now() - timedelta(days=1), area="x")
        Activity.objects.create(host=self.anna, title="Called off", description="x",
                                starts_at=timezone.now() + timedelta(days=1), area="x",
                                status=Activity.Status.CANCELLED)
        for activity in Activity.objects.all():
            update_activity_embedding(activity)
        response = self.client.get(reverse("activities:list"))
        self.assertContains(response, "Run with Anna")
        self.assertNotContains(response, "Old run")
        self.assertNotContains(response, "Called off")


class CommunityActivityTests(TestCase):

    def setUp(self):
        self.jonas = User.objects.create_user(username="jonas", email="j@example.com", password="pw", name="Jonas")
        self.lena = User.objects.create_user(username="lena", email="l@example.com", password="pw", name="Lena")
        self.tom = User.objects.create_user(username="tom", email="t@example.com", password="pw", name="Tom")
        self.community = Community.objects.create(name="Isar Morning Runners", description="Runs", created_by=self.jonas)
        CommunityMember.objects.create(community=self.community, user=self.jonas,
                                   role=CommunityMember.Role.ADMIN, status=CommunityMember.Status.ACCEPTED)
        CommunityMember.objects.create(community=self.community, user=self.lena, status=CommunityMember.Status.ACCEPTED)
        self.intervals = Activity.objects.create(
            host=self.jonas, community=self.community, title="Thursday intervals", description="Intervals",
            starts_at=timezone.now() + timedelta(days=1), area="Reichenbachbrücke", capacity=10,
        )

    def test_only_admin_creates_community_activities(self):
        self.client.force_login(self.lena)
        response = self.client.get(reverse("activities:create_for_community", args=[self.community.pk]))
        self.assertEqual(response.status_code, 403)

    def test_admin_creates_community_activity_as_join(self):
        self.client.force_login(self.jonas)
        self.client.post(reverse("activities:create_for_community", args=[self.community.pk]), {
            "title": "Sunday long run", "description": "15 km",
            "starts_at": (timezone.now() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
            "area": "Isar", "capacity": 8,
        })
        activity = Activity.objects.get(title="Sunday long run")
        self.assertEqual(activity.community, self.community)
        self.assertEqual(activity.join_mode, Activity.JoinMode.OPEN)

    def test_member_joins_straight_away(self):
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:join", args=[self.intervals.pk]))
        self.assertTrue(self.intervals.is_going(self.lena))

    def test_non_member_cannot_join_or_ask(self):
        self.client.force_login(self.tom)
        self.client.post(reverse("activities:join", args=[self.intervals.pk]))
        self.client.post(reverse("activities:ask_to_join", args=[self.intervals.pk]), {"note": "hi"})
        self.assertFalse(ActivityParticipant.objects.filter(user=self.tom).exists())

    def test_everyone_can_see_community_activity(self):
        self.client.force_login(self.tom)
        update_activity_embedding(self.intervals)
        response = self.client.get(reverse("activities:list"))
        self.assertContains(response, "Thursday intervals")
