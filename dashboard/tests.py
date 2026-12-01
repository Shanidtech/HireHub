from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from applications.models import ApplicationStatusHistory, JobApplication
from candidates.models import CandidateProfile
from companies.models import Company
from core.testing import (
    make_admin, make_application, make_candidate, make_category, make_company, make_job, make_recruiter,
)
from interviews.models import Interview
from jobs.models import Job, JobCategory


class StatisticsScopeTests(TestCase):
    def test_candidate_stats_are_own_only(self):
        me, other = make_candidate(), make_candidate()
        job = make_job()
        make_application(me, job, status="reviewing")
        make_application(me, make_job(), status="shortlisted")
        make_application(other, job, status="shortlisted")
        app = JobApplication.objects.filter(candidate=me, status="shortlisted").first()
        Interview.objects.create(application=app, scheduled_at=timezone.now() + timedelta(days=2),
                                 mode="online", meeting_link="https://meet.example.com/x")
        self.client.force_login(me.user)
        stats = self.client.get(reverse("dashboard:candidate")).context["stats"]
        self.assertEqual(stats, {"total": 2, "reviewing": 1, "shortlisted": 1, "upcoming_interviews": 1})

    def test_recruiter_stats_are_company_scoped(self):
        rec = make_recruiter()
        mine = make_job(rec.company)
        make_job(rec.company, status="closed")
        make_job(rec.company, status="draft")
        make_application(make_candidate(), mine)
        make_application(make_candidate(), mine, status="shortlisted")
        make_application(make_candidate(), make_job())  # someone else's job
        self.client.force_login(rec.user)
        stats = self.client.get(reverse("dashboard:recruiter")).context["stats"]
        self.assertEqual(stats["total_jobs"], 3)
        self.assertEqual(stats["published_jobs"], 1)
        self.assertEqual(stats["closed_jobs"], 1)
        self.assertEqual(stats["total_applications"], 2)
        self.assertEqual(stats["awaiting_review"], 1)
        self.assertEqual(stats["shortlisted"], 1)
        response = self.client.get(reverse("dashboard:recruiter_statistics"))
        self.assertEqual(response.context["total"], 2)

    def test_admin_stats_are_platform_wide(self):
        make_candidate(); make_recruiter(); make_application()
        self.client.force_login(make_admin())
        stats = self.client.get(reverse("dashboard:admin")).context["stats"]
        self.assertEqual(stats["candidates"], CandidateProfile.objects.count())
        self.assertEqual(stats["companies"], Company.objects.count())
        self.assertEqual(stats["applications"], 1)


class AdminDashboardTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)

    def test_pages_render(self):
        app = make_application()
        for name, args in [
            ("dashboard:admin", []), ("dashboard:admin_candidates", []), ("dashboard:admin_companies", []),
            ("dashboard:admin_recruiters", []), ("dashboard:admin_jobs", []), ("dashboard:admin_categories", []),
            ("dashboard:admin_applications", []), ("dashboard:admin_interviews", []), ("dashboard:admin_history", []),
            ("dashboard:admin_candidate_detail", [app.candidate.pk]),
            ("dashboard:admin_application_detail", [app.pk]),
            ("dashboard:admin_category_create", []),
        ]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200)

    def test_ordinary_users_blocked_from_every_admin_view(self):
        names = ["dashboard:admin", "dashboard:admin_candidates", "dashboard:admin_companies",
                 "dashboard:admin_jobs", "dashboard:admin_categories", "dashboard:admin_applications",
                 "dashboard:admin_interviews", "dashboard:admin_history", "dashboard:admin_category_create"]
        for user in (make_candidate().user, make_recruiter().user):
            self.client.force_login(user)
            for name in names:
                with self.subTest(user=user.username, name=name):
                    self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("dashboard:admin")).status_code, 302)

    def test_category_crud_and_protection(self):
        self.client.post(reverse("dashboard:admin_category_create"), {"name": "Legal", "description": "d"})
        cat = JobCategory.objects.get(name="Legal")
        self.assertEqual(cat.slug, "legal")
        self.client.post(reverse("dashboard:admin_category_create"), {"name": "legal"})
        self.assertEqual(JobCategory.objects.filter(name__iexact="legal").count(), 1)
        self.client.post(reverse("dashboard:admin_category_edit", args=[cat.pk]), {"name": "Legal Ops", "description": ""})
        cat.refresh_from_db()
        self.assertEqual(cat.name, "Legal Ops")
        make_job(category=cat)
        self.client.post(reverse("dashboard:admin_category_delete", args=[cat.pk]))
        self.assertTrue(JobCategory.objects.filter(pk=cat.pk).exists())
        empty = make_category()
        self.client.post(reverse("dashboard:admin_category_delete", args=[empty.pk]))
        self.assertFalse(JobCategory.objects.filter(pk=empty.pk).exists())

    def test_recruiter_cannot_manage_categories(self):
        self.client.force_login(make_recruiter().user)
        cat = make_category()
        self.assertEqual(self.client.post(reverse("dashboard:admin_category_delete", args=[cat.pk])).status_code, 403)
        self.assertTrue(JobCategory.objects.filter(pk=cat.pk).exists())

    def test_toggle_candidate_active(self):
        cand = make_candidate()
        self.client.post(reverse("dashboard:admin_candidate_toggle", args=[cand.pk]))
        cand.user.refresh_from_db()
        self.assertFalse(cand.user.is_active)
        self.assertEqual(self.client.get(reverse("dashboard:admin_candidate_toggle", args=[cand.pk])).status_code, 405)

    def test_admin_cannot_deactivate_self_or_staff(self):
        other_admin = make_admin()
        cand = make_candidate()
        cand.user.is_staff = True
        cand.user.save()
        self.client.post(reverse("dashboard:admin_candidate_toggle", args=[cand.pk]))
        cand.user.refresh_from_db()
        self.assertTrue(cand.user.is_active)

    def test_job_actions_and_protected_deletes(self):
        job = make_job()
        self.client.post(reverse("dashboard:admin_job_close", args=[job.pk]))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.CLOSED)
        self.client.post(reverse("dashboard:admin_job_publish", args=[job.pk]))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PUBLISHED)
        make_application(make_candidate(), job)
        self.client.post(reverse("dashboard:admin_job_delete", args=[job.pk]))
        self.assertTrue(Job.objects.filter(pk=job.pk).exists())
        company = make_company()
        make_job(company)
        self.client.post(reverse("dashboard:admin_company_delete", args=[company.pk]))
        self.assertTrue(Company.objects.filter(pk=company.pk).exists())

    def test_history_page_is_read_only(self):
        app = make_application()
        response = self.client.get(reverse("dashboard:admin_history"))
        self.assertContains(response, app.candidate.full_name)
        entry = ApplicationStatusHistory.objects.first()
        admin_url = reverse("admin:applications_applicationstatushistory_change", args=[entry.pk])
        self.assertEqual(self.client.post(admin_url, {"note": "tamper"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("admin:applications_applicationstatushistory_delete", args=[entry.pk]), {"post": "yes"}).status_code, 403)
