from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from accounts.models import User
from activities.models import Activity, ActivityParticipant
from communities.models import Community, CommunityMember
from .models import Chat, Message
from .services import create_chat_for, post_system_message


class ActivityChatTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(name='Host', email='host@example.com')
        self.guest = User.objects.create_user(name='Guest', email='guest@example.com')
        self.activity = Activity.objects.create(created_by=self.host, title='Hiking', address='Station',
                                                ends_at=timezone.now() + timedelta(hours=25),
                                                starts_at=timezone.now() + timedelta(days=1))
        self.room = reverse('chat:chats_room', args=[self.activity.chat.pk])
        self.send = reverse('chat:send_message', args=[self.activity.chat.pk])
        self.detail = reverse('activities:detail', args=[self.activity.pk])

    def test_system_message_in_existing_room(self):
        post_system_message(self.activity, 'Meet at noon')
        message = Message.objects.get(chat=self.activity.chat)
        self.assertEqual(message.kind, 'system')
        self.assertIsNone(message.sender)
        self.client.force_login(self.host)
        response = self.client.get(self.room)
        self.assertContains(response, '<p class="system-message">Meet at noon</p>', html=True)
        self.assertNotContains(response, 'bubble-name')
        self.assertNotContains(response, 'Deleted user')

    def test_system_message_recreates_missing_chat(self):
        self.activity.chat.delete()
        post_system_message(self.activity, 'New time')
        chat = Chat.objects.get(activity=self.activity, kind='activity')
        self.assertEqual(Message.objects.get(chat=chat).body, 'New time')

    def test_chat_helper_preserves_community_calls(self):
        community = Community.objects.create(name='Walkers', usual_location='Park')
        chat = create_chat_for(community)
        self.assertEqual(chat.kind, 'community')
        self.assertEqual(create_chat_for(community=community), chat)
        with self.assertRaises(ValueError):
            create_chat_for(community, activity=self.activity)
        with self.assertRaises(ValueError):
            create_chat_for()

    def test_private_chat_order_and_constraints(self):
        chat = Chat.objects.create(kind='private', user_a=self.guest, user_b=self.host)
        chat.refresh_from_db()
        self.assertEqual((chat.user_a_id, chat.user_b_id), (self.host.pk, self.guest.pk))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Chat.objects.create(kind='private', user_a=self.host, user_b=self.guest)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Chat.objects.create(kind='activity')
        self.host.delete()
        chat.refresh_from_db()
        self.assertIsNone(chat.user_a)
        self.assertEqual(chat.user_b, self.guest)

    def test_missing_sender_and_creator(self):
        Message.objects.create(chat=self.activity.chat, sender=self.host, body='Hi')
        self.activity.participants.create(user=self.guest, status='accepted')
        self.host.delete()
        self.client.force_login(self.guest)
        self.assertContains(self.client.get(self.room), 'Deleted user')
        self.assertContains(self.client.get(self.detail), 'Hiking')

    def assert_access(self, allowed):
        check = self.assertContains if allowed else self.assertNotContains
        check(self.client.get(reverse('chat:chat_list')), self.room)
        check(self.client.get(self.detail), self.room)
        self.assertEqual(self.client.get(self.room).status_code, 200 if allowed else 403)
        before = Message.objects.count()
        response = self.client.post(self.send, {'message': 'Hello'})
        self.assertEqual(response.status_code, 302 if allowed else 403)
        self.assertEqual(Message.objects.count(), before + int(allowed))

    def test_request_approval_and_leaving_update_access(self):
        self.client.force_login(self.guest)
        self.client.post(reverse('activities:ask_to_join', args=[self.activity.pk]))
        participant = ActivityParticipant.objects.get(user=self.guest)
        self.assert_access(False)
        self.client.force_login(self.host)
        self.assert_access(True)
        self.client.post(reverse('activities:respond', args=[self.activity.pk, participant.pk]),
                         {'decision': 'accept'})
        self.client.force_login(self.guest)
        self.assert_access(True)
        self.client.post(reverse('activities:leave', args=[self.activity.pk]))
        self.assert_access(False)

    def test_community_member_gets_activity_chat_only_after_joining(self):
        community = Community.objects.create(name='Walkers', created_by=self.host, usual_location='Park')
        community_chat = Chat.objects.create(community=community, kind='community')
        self.activity.join_mode = Activity.JoinMode.MEMBERS
        self.activity.community = community
        self.activity.save()
        self.client.force_login(self.guest)
        community_send = reverse('chat:send_message', args=[community_chat.pk])
        self.assertEqual(self.client.post(community_send, {'message': 'Hi'}).status_code, 403)
        CommunityMember.objects.create(community=community, user=self.guest, status=CommunityMember.Status.ACCEPTED)
        self.assertRedirects(self.client.post(community_send, {'message': 'Hi'}),
                             reverse('chat:chats_room', args=[community_chat.pk]))
        self.assert_access(False)
        self.client.post(reverse('activities:join', args=[self.activity.pk]))
        self.assert_access(True)
