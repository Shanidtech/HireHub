from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.testing import make_application, make_candidate, make_job, make_recruiter

from .forms import InterviewForm
from .models import Interview


def when(days=3):
    return (timezone.localtime() + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")


class InterviewTests(TestCase):
    def setUp(self):
        self.rec = make_recruiter()
        self.job = make_job(self.rec.company)
        self.cand = make_candidate()
        self.app = make_application(self.cand, self.job, status="shortlisted")
        self.client.force_login(self.rec.user)
        self.schedule_url = reverse("interviews:schedule", args=[self.app.pk])

    def online(self, **extra):
        data = {"scheduled_at": when(), "mode": "online", "meeting_link": "https://meet.example.com/x", "notes": "n"}
        data.update(extra)
        return data

    def test_schedule_online_interview(self):
        response = self.client.post(self.schedule_url, self.online())
        self.assertRedirects(response, reverse("applications:recruiter_detail", args=[self.app.pk]))
        iv = Interview.objects.get()
        self.assertEqual((iv.status, iv.scheduled_by, iv.application), ("scheduled", self.rec.user, self.app))

    def test_schedule_offline_interview(self):
        self.client.post(self.schedule_url, {"scheduled_at": when(), "mode": "offline", "location": "HQ, Floor 2"})
        self.assertEqual(Interview.objects.get().location, "HQ, Floor 2")

    def test_validation_rules(self):
        cases = {
            "online without link": ({"meeting_link": ""}, "meeting_link"),
            "past date": ({"scheduled_at": when(-1)}, "scheduled_at"),
        }
        for label, (override, field) in cases.items():
            with self.subTest(label):
                form = InterviewForm(data=self.online(**override))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)
        form = InterviewForm(data={"scheduled_at": when(), "mode": "offline", "location": "  "})
        self.assertFalse(form.is_valid())
        self.assertIn("location", form.errors)
        self.assertEqual(self.client.post(self.schedule_url, self.online(meeting_link="")).status_code, 200)
        self.assertEqual(Interview.objects.count(), 0)

    def test_cannot_schedule_for_ineligible_status(self):
        self.app.status = "submitted"
        self.app.save()
        self.client.post(self.schedule_url, self.online())
        self.assertEqual(Interview.objects.count(), 0)

    def test_reschedule_cancel_complete(self):
        self.client.post(self.schedule_url, self.online())
        iv = Interview.objects.get()
        original = iv.scheduled_at
        self.client.post(reverse("interviews:edit", args=[iv.pk]), self.online(scheduled_at=when(6)))
        iv.refresh_from_db()
        self.assertEqual((iv.status, iv.reschedule_count, iv.previous_scheduled_at), ("rescheduled", 1, original))
        self.client.post(reverse("interviews:edit", args=[iv.pk]), self.online(scheduled_at=iv.scheduled_at.astimezone(timezone.get_current_timezone()).strftime("%Y-%m-%dT%H:%M"), notes="edited"))
        iv.refresh_from_db()
        self.assertEqual(iv.reschedule_count, 1)  # unchanged time is not a reschedule
        self.client.post(reverse("interviews:cancel", args=[iv.pk]))
        iv.refresh_from_db()
        self.assertEqual(iv.status, "cancelled")
        response = self.client.get(reverse("interviews:edit", args=[iv.pk]))
        self.assertRedirects(response, reverse("interviews:recruiter_list"))

    def test_complete(self):
        self.client.post(self.schedule_url, self.online())
        iv = Interview.objects.get()
        self.client.post(reverse("interviews:complete", args=[iv.pk]))
        iv.refresh_from_db()
        self.assertEqual(iv.status, "completed")

    def test_state_changes_require_post(self):
        self.client.post(self.schedule_url, self.online())
        iv = Interview.objects.get()
        self.assertEqual(self.client.get(reverse("interviews:cancel", args=[iv.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse("interviews:complete", args=[iv.pk])).status_code, 405)

    def test_other_company_cannot_access(self):
        self.client.post(self.schedule_url, self.online())
        iv = Interview.objects.get()
        self.client.force_login(make_recruiter().user)
        self.assertEqual(self.client.get(self.schedule_url).status_code, 404)
        self.assertEqual(self.client.post(self.schedule_url, self.online()).status_code, 404)
        self.assertEqual(self.client.get(reverse("interviews:edit", args=[iv.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("interviews:cancel", args=[iv.pk])).status_code, 404)
        iv.refresh_from_db()
        self.assertEqual(iv.status, "scheduled")
        self.assertEqual(len(self.client.get(reverse("interviews:recruiter_list")).context["page_obj"]), 0)

    def test_candidate_sees_only_own_interviews(self):
        mine = Interview.objects.create(application=self.app, scheduled_at=timezone.now() + timedelta(days=2),
                                        mode="online", meeting_link="https://meet.example.com/mine")
        other_app = make_application(make_candidate(), self.job, status="shortlisted")
        Interview.objects.create(application=other_app, scheduled_at=timezone.now() + timedelta(days=2),
                                 mode="online", meeting_link="https://meet.example.com/secret")
        self.client.force_login(self.cand.user)
        response = self.client.get(reverse("interviews:candidate_list"))
        self.assertEqual([i.pk for i in response.context["interviews"]], [mine.pk])
        self.assertNotContains(response, "meet.example.com/secret")
        self.assertEqual(self.client.get(reverse("interviews:recruiter_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("interviews:edit", args=[mine.pk])).status_code, 403)
