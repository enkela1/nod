from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from activities.models import Activity
from communities.models import Community
from .models import Notification
from .services import notify


class NotifyTests(TestCase):
    def setUp(self):
        self.anna = User.objects.create_user(email='anna@example.com', name='Anna')
        self.tom = User.objects.create_user(email='tom@example.com', name='Tom')

    def test_one_notification_per_person_with_links(self):
        club = Community.objects.create(name='Walkers', usual_location='Park')
        start = timezone.now() + timedelta(days=1)
        walk = Activity.objects.create(community=club, title='Walk', starts_at=start,
                                       ends_at=start + timedelta(hours=1))
        same_person = User.objects.get(pk=self.anna.pk)
        notify([self.anna, self.tom, same_person], 'activity_changed', 'New time',
               activity=walk, community=club)
        self.assertCountEqual([n.user for n in Notification.objects.all()], [self.anna, self.tom])
        self.assertEqual(Notification.objects.filter(kind='activity_changed', text='New time',
                         activity=walk, community=club, from_user=None).count(), 2)

    def test_empty_recipients(self):
        notify([], 'removed', 'You were removed')
        self.assertFalse(Notification.objects.exists())

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            notify([self.anna], 'unknown', 'Update')
        self.assertFalse(Notification.objects.exists())

    def test_sender_only_allowed_for_friend_requests(self):
        for kind in Notification.Kind:
            if kind != Notification.Kind.FRIEND_REQUEST:
                with self.subTest(kind=kind), self.assertRaises(ValueError):
                    notify([self.anna], kind, 'Update', from_user=self.tom)
        notify([self.anna], 'friend_request', 'Friend request', from_user=self.tom)
        self.assertEqual(Notification.objects.get().from_user, self.tom)
