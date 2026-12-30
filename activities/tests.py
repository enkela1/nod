from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Tag, User
from communities.models import Community, CommunityMember
from ranking.services import update_activity_embedding
from .models import Activity, ActivityParticipant, ActivityRating
from .services import drop_community

Status = ActivityParticipant.Status


class ActivityTests(TestCase):

    def setUp(self):
        self.anna = User.objects.create_user(email="anna@example.com", name="Anna")
        self.lena = User.objects.create_user(email="lena@example.com", name="Lena")
        self.tom = User.objects.create_user(email="tom@example.com", name="Tom")
        self.run = Activity.objects.create(
            created_by=self.anna, title="Run with Anna", description="Easy 5 km along the Isar",
            ends_at=timezone.now() + timedelta(days=2, hours=1), address="Bridge",
            starts_at=timezone.now() + timedelta(days=2), area="Maxvorstadt", capacity=3,
        )

    def test_drop_community_preserves_participants_and_requests(self):
        self.run.community = Community.objects.create(name='Runners', usual_location='Park')
        self.run.join_mode = 'members'
        self.run.save()
        self.run.participants.create(user=self.lena, status=Status.ACCEPTED)
        self.run.participants.create(user=self.tom, status=Status.REQUESTED, note='Hi!')
        before = list(self.run.participants.values())
        drop_community(self.run)
        self.run.refresh_from_db()
        self.assertIsNone(self.run.community_id)
        self.assertEqual(self.run.join_mode, 'ask')
        self.assertCountEqual(self.run.participants.values(), before)

    def test_drop_community_keeps_other_join_modes(self):
        club = Community.objects.create(name='Runners', usual_location='Park')
        for mode in ('open', 'ask'):
            with self.subTest(mode=mode):
                self.run.community = club
                self.run.join_mode = mode
                self.run.save()
                drop_community(self.run)
                self.run.refresh_from_db()
                self.assertIsNone(self.run.community_id)
                self.assertEqual(self.run.join_mode, mode)

    def test_drop_without_community_does_nothing(self):
        self.run.join_mode = 'members'
        self.run.save()
        drop_community(self.run)
        self.run.refresh_from_db()
        self.assertEqual(self.run.join_mode, 'members')

    def ask(self, user, activity=None, note="Hi!"):
        self.client.force_login(user)
        return self.client.post(reverse("activities:ask_to_join", args=[(activity or self.run).pk]), {"note": note})

    # creating

    def test_admin_add_reuses_creator_host_row(self):
        admin = User.objects.create_superuser(email="admin@example.com", name="Admin", password="secret")
        self.client.force_login(admin)
        day = (timezone.localdate() + timedelta(days=1)).isoformat()
        response = self.client.post(reverse("admin:activities_activity_add"), {
            "created_by": self.anna.pk, "title": "Morning walk", "description": "Walk by the river",
            "starts_at_0": day, "starts_at_1": "09:00", "ends_at_0": day, "ends_at_1": "10:00",
            "area": "Isar", "address": "Bridge", "join_mode": "ask", "status": "active",
            "participants-TOTAL_FORMS": "2", "participants-INITIAL_FORMS": "0",
            "participants-0-user": self.anna.pk, "participants-0-role": "participant",
            "participants-0-status": "requested", "participants-0-note": "Bringing coffee",
            "participants-1-user": self.lena.pk, "participants-1-role": "participant",
            "participants-1-status": "requested", "_save": "Save",
        })
        self.assertRedirects(response, reverse("admin:activities_activity_changelist"))
        activity = Activity.objects.get(title="Morning walk")
        self.assertEqual(activity.participants.count(), 2)
        host = activity.hosts().get()
        self.assertEqual(host.user, self.anna)
        self.assertEqual(host.note, "Bringing coffee")
        self.assertEqual(activity.pending_requests().get().user, self.lena)

    def test_create_sets_host(self):
        running = Tag.objects.get(name="Running")
        self.client.force_login(self.lena)
        response = self.client.post(reverse("activities:create"), {
            "title": "Coffee & German practice", "description": "Practise German over coffee",
            "starts_at": (timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "ends_at": (timezone.now() + timedelta(days=1, hours=1)).strftime("%Y-%m-%dT%H:%M"),
            "area": "Schwabing", "address": "Platz 1", "capacity": "", "join_mode": "ask", "tags": [running.pk],
        })
        activity = Activity.objects.get(title="Coffee & German practice")
        self.assertRedirects(response, reverse("activities:detail", args=[activity.pk]))
        self.assertEqual(activity.created_by, self.lena)
        self.assertIsNone(activity.capacity)
        row = activity.participants.get()
        self.assertEqual((row.user, row.role, row.status), (self.lena, "host", "accepted"))
        self.assertEqual(activity.going_count(), 1)

    def test_multiple_hosts_and_unlimited_capacity(self):
        self.run.capacity = None
        self.run.join_mode = Activity.JoinMode.OPEN
        self.run.save()
        self.run.participants.create(user=self.lena, role="host", status="accepted")
        self.assertTrue(self.run.is_host(self.lena))
        self.assertEqual(self.run.going_count(), 2)
        self.client.force_login(self.tom)
        self.client.post(reverse("activities:join", args=[self.run.pk]))
        self.assertEqual(self.run.going_count(), 3)
        self.assertIsNone(self.run.spots_left())
        self.assertFalse(self.run.is_full())

    def test_one_participation_and_rating_per_user(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.run.participants.create(user=self.anna)
        ActivityRating.objects.create(activity=self.run, user=self.lena, stars=None)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ActivityRating.objects.create(activity=self.run, user=self.lena, stars=5)

    def test_cannot_create_in_the_past(self):
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:create"), {
            "title": "Too late", "description": "x",
            "starts_at": (timezone.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "ends_at": (timezone.now() - timedelta(hours=23)).strftime("%Y-%m-%dT%H:%M"),
            "area": "Schwabing", "address": "Platz 1", "capacity": 4, "join_mode": "ask",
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
        for p in self.run.pending_requests():
            self.client.post(reverse("activities:respond", args=[self.run.pk, p.pk]), {"decision": "accept"})
        self.assertEqual(self.run.accepted_participants().count(), 2)

    def test_cancel_request(self):
        self.ask(self.lena)
        row = self.run.pending_requests().get()
        self.client.post(reverse("activities:cancel_request", args=[self.run.pk]))
        row.refresh_from_db()
        self.assertEqual(row.status, Status.WITHDRAWN)
        self.ask(self.lena, note="Again")
        row.refresh_from_db()
        self.assertEqual((row.status, row.note), (Status.REQUESTED, "Again"))

    def test_removed_cannot_ask_or_join(self):
        row = self.run.participants.create(user=self.lena, status=Status.REMOVED)
        self.ask(self.lena)
        self.run.join_mode = Activity.JoinMode.OPEN
        self.run.save()
        self.client.post(reverse("activities:join", args=[self.run.pk]))
        row.refresh_from_db()
        self.assertEqual(row.status, Status.REMOVED)

    def test_host_cannot_ask_own_activity(self):
        self.ask(self.anna)
        self.assertFalse(self.run.pending_requests().exists())
        for action in ("leave", "cancel_request"):
            self.client.post(reverse(f"activities:{action}", args=[self.run.pk]))
            self.assertTrue(self.run.is_host(self.anna))
        plans = self.client.get(reverse("activities:plans"))
        self.assertEqual(plans.context["hosting"], [self.run])
        self.assertEqual(plans.context["going"], [])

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
        Activity.objects.create(created_by=self.anna, title="Old run", description="x", address="x",
                                ends_at=timezone.now() - timedelta(hours=23),
                                starts_at=timezone.now() - timedelta(days=1), area="x")
        Activity.objects.create(created_by=self.anna, title="Called off", description="x", address="x",
                                ends_at=timezone.now() + timedelta(hours=25),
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
        self.jonas = User.objects.create_user(email="j@example.com", name="Jonas")
        self.lena = User.objects.create_user(email="l@example.com", name="Lena")
        self.tom = User.objects.create_user(email="t@example.com", name="Tom")
        self.community = Community.objects.create(name="Isar Morning Runners", description="Runs", created_by=self.jonas, usual_location="Isar")
        CommunityMember.objects.create(community=self.community, user=self.jonas,
                                   role=CommunityMember.Role.ADMIN, status=CommunityMember.Status.ACCEPTED)
        CommunityMember.objects.create(community=self.community, user=self.lena, status=CommunityMember.Status.ACCEPTED)
        self.intervals = Activity.objects.create(
            created_by=self.jonas, community=self.community, title="Thursday intervals", description="Intervals",
            ends_at=timezone.now() + timedelta(hours=25), address="Bridge", join_mode=Activity.JoinMode.MEMBERS,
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
            "ends_at": (timezone.now() + timedelta(days=3, hours=1)).strftime("%Y-%m-%dT%H:%M"),
            "area": "Isar", "address": "Bridge", "capacity": 8,
        })
        activity = Activity.objects.get(title="Sunday long run")
        self.assertEqual(activity.community, self.community)
        self.assertEqual(activity.join_mode, Activity.JoinMode.MEMBERS)

    def test_member_joins_straight_away(self):
        self.client.force_login(self.lena)
        self.client.post(reverse("activities:join", args=[self.intervals.pk]))
        self.assertTrue(self.intervals.is_going(self.lena))

    def test_non_member_must_ask(self):
        self.client.force_login(self.tom)
        self.client.post(reverse("activities:join", args=[self.intervals.pk]))
        self.assertFalse(self.intervals.is_going(self.tom))
        self.client.post(reverse("activities:ask_to_join", args=[self.intervals.pk]), {"note": "hi"})
        self.assertEqual(self.intervals.pending_requests().get().user, self.tom)

    def test_everyone_can_see_community_activity(self):
        self.client.force_login(self.tom)
        update_activity_embedding(self.intervals)
        response = self.client.get(reverse("activities:list"))
        self.assertContains(response, "Thursday intervals")
