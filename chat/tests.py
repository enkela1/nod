from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from accounts.models import User
from activities.models import Activity, ActivityParticipant
from communities.models import Community, CommunityMember
from .models import Chat, Message


class ActivityChatTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(username='host', email='host@example.com')
        self.guest = User.objects.create_user(username='guest', email='guest@example.com')
        self.activity = Activity.objects.create(host=self.host, title='Hiking',
                                                starts_at=timezone.now() + timedelta(days=1))
        self.room = reverse('chat:chats_room', args=[self.activity.chat.pk])
        self.send = reverse('chat:send_message', args=[self.activity.chat.pk])
        self.detail = reverse('activities:detail', args=[self.activity.pk])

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
        community = Community.objects.create(name='Walkers', created_by=self.host)
        community_chat = Chat.objects.create(community=community)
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
