import shutil
import tempfile
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.testing import (
    make_application, make_candidate, make_job, make_recruiter, pdf_file,
)

from .models import ApplicationStatusHistory, JobApplication, SavedJob
from .services import change_status, submit_application

TMP_MEDIA = tempfile.mkdtemp(prefix="hirehub-test-media-")
LETTER = "I am very interested in this role and believe I am a strong fit."


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ApplicationModelTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def test_unique_application_constraint(self):
        cand, job = make_candidate(), make_job()
        make_application(cand, job)
        with self.assertRaises(IntegrityError), transaction.atomic():
            JobApplication.objects.create(candidate=cand, job=job, cover_letter="again")

    def test_unique_saved_job_constraint(self):
        cand, job = make_candidate(), make_job()
        SavedJob.objects.create(candidate=cand, job=job)
        with self.assertRaises(IntegrityError), transaction.atomic():
            SavedJob.objects.create(candidate=cand, job=job)

    def test_history_is_immutable(self):
        entry = make_application().status_history.first()
        entry.note = "tamper"
        with self.assertRaises(PermissionError):
            entry.save()
        with self.assertRaises(PermissionError):
            entry.delete()

    def test_deleting_job_or_candidate_with_applications_is_protected(self):
        app = make_application()
        with self.assertRaises(ProtectedError):
            app.job.delete()
        with self.assertRaises(ProtectedError):
            app.candidate.delete()

    def test_submit_creates_application_and_initial_history(self):
        cand = make_candidate(resume=True)
        app = submit_application(cand, make_job(), LETTER)
        self.assertEqual(app.status, JobApplication.Status.SUBMITTED)
        history = list(app.status_history.all())
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].new_status, "submitted")
        self.assertTrue(app.resume)
        self.assertNotEqual(app.resume.name, cand.resume.name)  # snapshot copy

    def test_submit_requires_a_resume(self):
        with self.assertRaises(ValidationError):
            submit_application(make_candidate(), make_job(), LETTER)

    def test_submit_handles_missing_resume_file_safely(self):
        cand = make_candidate(resume=True)
        cand.resume.storage.delete(cand.resume.name)
        with self.assertRaises(ValidationError):
            submit_application(cand, make_job(), LETTER)

    def test_submit_rejects_duplicate_closed_draft_and_past_deadline(self):
        cand = make_candidate(resume=True)
        job = make_job()
        submit_application(cand, job, LETTER)
        with self.assertRaises(ValidationError):
            submit_application(cand, job, LETTER)
        for bad in (make_job(status="closed"), make_job(status="draft"),
                    make_job(application_deadline=timezone.localdate() - timedelta(days=1))):
            with self.assertRaises(ValidationError):
                submit_application(cand, bad, LETTER)

    def test_status_transitions_and_history(self):
        app = make_application()
        user = make_recruiter().user
        app, changed = change_status(app, "reviewing", user, "looking")
        self.assertTrue(changed)
        app, changed = change_status(app, "reviewing", user)
        self.assertFalse(changed)  # no duplicate history row
        self.assertEqual(app.status_history.count(), 2)
        change_status(app, "rejected", user)
        with self.assertRaises(ValidationError):
            change_status(app, "accepted", user)  # rejected -> accepted is illegal
        app.refresh_from_db()
        self.assertEqual(app.status, "rejected")
        change_status(app, "reviewing", user)  # re-open is allowed

    def test_submitted_cannot_jump_to_accepted(self):
        with self.assertRaises(ValidationError):
            change_status(make_application(), "accepted", make_recruiter().user)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ApplicationViewTests(TestCase):
    def setUp(self):
        self.cand = make_candidate(resume=True)
        self.job = make_job()
        self.client.force_login(self.cand.user)

    def test_apply_flow(self):
        url = reverse("applications:apply", args=[self.job.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {"cover_letter": LETTER})
        app = JobApplication.objects.get(candidate=self.cand, job=self.job)
        self.assertRedirects(response, reverse("applications:my_application_detail", args=[app.pk]))
        self.assertEqual(app.status_history.count(), 1)

    def test_apply_with_specific_resume(self):
        cand = make_candidate()
        self.client.force_login(cand.user)
        self.client.post(reverse("applications:apply", args=[self.job.pk]),
                         {"cover_letter": LETTER, "resume": pdf_file("mine.pdf")})
        self.assertTrue(JobApplication.objects.get(candidate=cand).resume)

    def test_short_cover_letter_rejected(self):
        response = self.client.post(reverse("applications:apply", args=[self.job.pk]), {"cover_letter": "short"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(JobApplication.objects.count(), 0)

    def test_duplicate_apply_blocked(self):
        url = reverse("applications:apply", args=[self.job.pk])
        self.client.post(url, {"cover_letter": LETTER})
        self.client.post(url, {"cover_letter": LETTER})
        self.assertEqual(JobApplication.objects.count(), 1)

    def test_cannot_apply_to_closed_draft_or_expired(self):
        for job in (make_job(status="closed"), make_job(status="draft"),
                    make_job(application_deadline=timezone.localdate() - timedelta(days=1))):
            self.client.post(reverse("applications:apply", args=[job.pk]), {"cover_letter": LETTER})
        self.assertEqual(JobApplication.objects.count(), 0)

    def test_recruiter_cannot_apply(self):
        self.client.force_login(make_recruiter().user)
        self.assertEqual(self.client.get(reverse("applications:apply", args=[self.job.pk])).status_code, 403)

    def test_candidate_cannot_see_others_applications(self):
        other_app = make_application()
        self.assertEqual(self.client.get(reverse("applications:my_application_detail", args=[other_app.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("applications:withdraw", args=[other_app.pk])).status_code, 404)

    def test_candidate_cannot_change_status_through_any_route(self):
        app = make_application(self.cand)
        response = self.client.post(reverse("applications:update_status", args=[app.pk]), {"new_status": "accepted"})
        self.assertEqual(response.status_code, 403)
        app.refresh_from_db()
        self.assertEqual(app.status, "submitted")

    def test_withdraw(self):
        app = make_application(self.cand)
        self.client.post(reverse("applications:withdraw", args=[app.pk]))
        app.refresh_from_db()
        self.assertEqual(app.status, "withdrawn")
        self.assertEqual(app.status_history.count(), 2)
        self.assertEqual(self.client.get(reverse("applications:withdraw", args=[app.pk])).status_code, 405)

    def test_cannot_withdraw_after_shortlisted(self):
        app = make_application(self.cand, status="shortlisted")
        self.client.post(reverse("applications:withdraw", args=[app.pk]))
        app.refresh_from_db()
        self.assertEqual(app.status, "shortlisted")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class RecruiterApplicationTests(TestCase):
    def setUp(self):
        self.rec = make_recruiter()
        self.job = make_job(self.rec.company)
        self.app = make_application(make_candidate(resume=True), self.job)
        self.app.resume.save("cv.pdf", pdf_file(), save=True)
        self.foreign = make_application(make_candidate(), make_job())
        self.client.force_login(self.rec.user)

    def test_list_scoped_to_company(self):
        response = self.client.get(reverse("applications:recruiter_list"))
        ids = {a.pk for a in response.context["page_obj"]}
        self.assertEqual(ids, {self.app.pk})

    def test_cannot_open_or_update_foreign_application(self):
        self.assertEqual(self.client.get(reverse("applications:recruiter_detail", args=[self.foreign.pk])).status_code, 404)
        r = self.client.post(reverse("applications:update_status", args=[self.foreign.pk]), {"new_status": "reviewing"})
        self.assertEqual(r.status_code, 404)
        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.status, "submitted")

    def test_status_update_with_note_creates_history(self):
        self.client.post(reverse("applications:update_status", args=[self.app.pk]),
                         {"new_status": "shortlisted", "note": "Great fit"})
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "shortlisted")
        entry = self.app.status_history.last()
        self.assertEqual((entry.previous_status, entry.new_status, entry.note), ("submitted", "shortlisted", "Great fit"))
        self.assertEqual(entry.changed_by, self.rec.user)

    def test_illegal_status_choice_rejected(self):
        self.client.post(reverse("applications:update_status", args=[self.app.pk]), {"new_status": "accepted"})
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "submitted")
        self.client.post(reverse("applications:update_status", args=[self.app.pk]), {"new_status": "withdrawn"})
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "submitted")

    def test_application_resume_download_permissions(self):
        url = reverse("applications:resume_download", args=[self.app.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(make_recruiter().user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(make_candidate().user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
