from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import Company
from apps.processes.models import Candidate, TestInvitation, TestProcess
from .models import CandidateResultSnapshot, CandidateResultFeedback, CandidateTestExperienceFeedback
from .inbox import unread_comment_count


class CandidateCommentInboxTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="inbox-user")
        self.colleague = User.objects.create_user(username="inbox-colleague")
        self.outsider = User.objects.create_user(username="inbox-outsider")
        self.company = Company.objects.create(name="Inbox company")
        self.process = TestProcess.objects.create(name="Inbox project", company=self.company, created_by=self.user)
        self.candidate = Candidate.objects.create(first_name="Demo", last_name="Candidate", email="inbox@example.com")
        invitation = TestInvitation.objects.create(process=self.process, candidate=self.candidate)
        self.snapshot = CandidateResultSnapshot.objects.create(invitation=invitation, candidate=self.candidate, process=self.process, content={"introduction": "Demo"})
        self.feedback = CandidateResultFeedback.objects.create(snapshot=self.snapshot, result_area="personality", response="recognises", comment="Submitted reflection")
        CandidateResultFeedback.objects.create(snapshot=self.snapshot, result_area="motivation", response="recognises", comment="")
        CandidateTestExperienceFeedback.objects.create(snapshot=self.snapshot, rating=4, comment="Submitted experience")
        self.scope = patch("apps.candidate_results.inbox.get_accessible_processes_for_user", side_effect=lambda user, **kwargs: (TestProcess.objects.filter(pk=self.process.pk) if user.pk in (self.user.pk, self.colleague.pk) else TestProcess.objects.none(), self.company))
        self.scope.start()
        self.addCleanup(self.scope.stop)
        self.url = reverse("core:candidate_comments")

    def test_listing_does_not_mark_read(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Submitted reflection")
        self.assertContains(response, "Submitted experience")
        self.assertEqual(response.context["total"], 2)
        self.assertEqual(unread_comment_count(self.user), 2)

    def test_read_is_per_user_and_edit_becomes_unread(self):
        self.client.force_login(self.user)
        self.client.post(self.url, {"snapshot": self.snapshot.pk, "area": "personality", "action": "read"})
        self.assertEqual(unread_comment_count(self.user), 1)
        self.assertEqual(unread_comment_count(self.colleague), 2)
        self.feedback.comment = "Edited reflection"
        self.feedback.save()
        self.assertEqual(unread_comment_count(self.user), 2)

    def test_scope_applies_to_get_and_post(self):
        self.client.force_login(self.outsider)
        response = self.client.get(self.url)
        self.assertEqual(response.context["total"], 0)
        self.assertNotContains(response, "Submitted reflection")
        self.assertEqual(self.client.post(self.url, {"snapshot": self.snapshot.pk, "area": "personality", "action": "read"}).status_code, 404)


    def test_latest_message_is_selected_without_reading(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.context["active_message"]["message_key"], response.context["rows"][0]["message_key"])
        self.assertEqual(unread_comment_count(self.user), 2)

    def test_select_unread_message_keeps_detail_visible(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {
            "snapshot": self.snapshot.pk, "area": "personality",
            "action": "select", "status": "unread",
        }, follow=True)
        self.assertEqual(response.context["active_message"]["area"], "personality")
        self.assertTrue(response.context["active_message"]["is_read"])
        self.assertEqual(len(response.context["rows"]), 1)
        self.assertEqual(unread_comment_count(self.colleague), 2)
        self.client.post(self.url, {"snapshot": self.snapshot.pk, "area": "personality", "action": "unread"})
        self.assertEqual(unread_comment_count(self.user), 2)

    def test_search_comment_text(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url, {"q": "Submitted reflection"})
        self.assertEqual(len(response.context["rows"]), 1)
        self.assertEqual(response.context["active_message"]["area"], "personality")
