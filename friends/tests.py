from django.contrib.auth.models import AnonymousUser
from django.db.models import QuerySet
from django.test import TestCase

from accounts.models import User
from .models import Friendship
from .services import are_friends, friends_of


class FriendshipTests(TestCase):
    def setUp(self):
        self.anna, self.tom, self.lena, self.max = [
            User.objects.create_user(name=name, email=f'{name}@example.com')
            for name in ('Anna', 'Tom', 'Lena', 'Max')
        ]
        Friendship.objects.create(from_user=self.anna, to_user=self.tom, status='accepted')
        Friendship.objects.create(from_user=self.lena, to_user=self.anna, status='accepted')
        Friendship.objects.create(from_user=self.anna, to_user=self.max, status='pending')
        Friendship.objects.create(from_user=self.max, to_user=self.tom, status='declined')

    def test_only_accepted_in_either_direction(self):
        self.assertTrue(are_friends(self.anna, self.tom))
        self.assertTrue(are_friends(self.tom, self.anna))
        self.assertFalse(are_friends(self.anna, self.max))
        self.assertFalse(are_friends(self.tom, self.max))
        self.assertFalse(are_friends(self.tom, self.lena))

    def test_self_and_anonymous(self):
        self.assertFalse(are_friends(self.anna, self.anna))
        self.assertFalse(are_friends(AnonymousUser(), self.tom))
        self.assertFalse(are_friends(self.tom, AnonymousUser()))
        self.assertFalse(friends_of(AnonymousUser()).exists())

    def test_queryset_returns_each_accepted_friend_once(self):
        friends = friends_of(self.anna)
        self.assertIsInstance(friends, QuerySet)
        self.assertCountEqual(friends, [self.tom, self.lena])
        self.assertFalse(friends_of(self.max).exists())
