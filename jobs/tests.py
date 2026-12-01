from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.testing import (
    make_candidate, make_category, make_company, make_job, make_recruiter,
)

from .forms import JobForm
from .models import Job


class JobModelTests(TestCase):
    def test_salary_range_validation(self):
        job = Job(
            company=make_company(),
            category=make_category(),
            title="Python Developer",
            description="Build things.",
            location="Kochi",
            required_skills="Python",
            minimum_salary=Decimal("500"),
            maximum_salary=Decimal("100"),
        )
        with self.assertRaises(ValidationError):
            job.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_job(minimum_salary=Decimal("500"), maximum_salary=Decimal("100"))

    def test_open_requires_published_and_deadline(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        self.assertTrue(make_job().is_open)
        self.assertFalse(make_job(status=Job.Status.DRAFT).is_open)
        self.assertFalse(make_job(status=Job.Status.CLOSED).is_open)
        self.assertFalse(make_job(application_deadline=yesterday).is_open)
        self.assertEqual(Job.objects.open().count(), 1)

    def test_status_transitions(self):
        job = make_job(status=Job.Status.DRAFT)
        job.transition_to(Job.Status.PUBLISHED)
        self.assertIsNotNone(job.published_at)
        job.transition_to(Job.Status.CLOSED)
        with self.assertRaises(ValidationError):
            make_job(status=Job.Status.PUBLISHED).transition_to(Job.Status.DRAFT)

    def test_cannot_publish_after_deadline(self):
        job = make_job(status=Job.Status.DRAFT, application_deadline=timezone.localdate() - timedelta(days=1))
        with self.assertRaises(ValidationError):
            job.transition_to(Job.Status.PUBLISHED)

    def test_job_form_rejects_past_deadline_and_bad_salary(self):
        category = make_category()
        form = JobForm(data={
            "title": "T", "category": category.pk, "description": "d", "location": "Kochi",
            "job_type": "full_time", "work_mode": "onsite", "minimum_salary": "900", "maximum_salary": "100",
            "experience_level": "entry", "required_skills": "x", "education_requirement": "any",
            "application_deadline": (timezone.localdate() - timedelta(days=2)).isoformat(), "vacancies": 0,
        })
        self.assertFalse(form.is_valid())
        for field in ("maximum_salary", "application_deadline", "vacancies"):
            self.assertIn(field, form.errors)


class PublicListingTests(TestCase):
    def setUp(self):
        self.python = make_category("Software")
        self.design = make_category("Design")
        self.acme = make_company("Acme Corp")
        self.a = make_job(self.acme, self.python, title="Django Developer", location="Kochi",
                          job_type="full_time", work_mode="remote", minimum_salary=500, maximum_salary=900,
                          education_requirement="bachelors")
        self.b = make_job(make_company("Globex"), self.design, title="Logo Designer", location="Chennai",
                          job_type="freelance", work_mode="onsite", minimum_salary=100, maximum_salary=200)
        self.c = make_job(self.acme, self.python, title="No Salary Role", location="Kochi")
        self.draft = make_job(status=Job.Status.DRAFT, title="Hidden Draft")
        self.closed = make_job(status=Job.Status.CLOSED, title="Hidden Closed")
        self.url = reverse("jobs:list")

    def titles(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        return {j.title for j in response.context["page_obj"]}

    def test_only_open_jobs_listed(self):
        self.assertEqual(self.titles(), {"Django Developer", "Logo Designer", "No Salary Role"})

    def test_keyword_searches_title_company_description(self):
        self.assertEqual(self.titles(q="django"), {"Django Developer"})
        self.assertEqual(self.titles(q="globex"), {"Logo Designer"})
        self.assertEqual(self.titles(q="things"), {"Django Developer", "Logo Designer", "No Salary Role"})

    def test_filters_and_combination(self):
        self.assertEqual(self.titles(location="chennai"), {"Logo Designer"})
        self.assertEqual(self.titles(job_type="freelance"), {"Logo Designer"})
        self.assertEqual(self.titles(work_mode="remote"), {"Django Developer"})
        self.assertEqual(self.titles(category="design"), {"Logo Designer"})
        self.assertEqual(self.titles(education="bachelors"), {"Django Developer"})
        self.assertEqual(self.titles(location="kochi", job_type="full_time"), {"Django Developer", "No Salary Role"})
        self.assertEqual(self.titles(location="kochi", work_mode="remote", q="django"), {"Django Developer"})

    def test_salary_overlap_excludes_unspecified(self):
        self.assertEqual(self.titles(min_salary=800), {"Django Developer"})
        self.assertEqual(self.titles(max_salary=150), {"Logo Designer"})
        self.assertEqual(self.titles(min_salary=150, max_salary=600), {"Django Developer", "Logo Designer"})

    def test_date_posted(self):
        Job.objects.filter(pk=self.b.pk).update(published_at=timezone.now() - timedelta(days=10))
        self.assertNotIn("Logo Designer", self.titles(posted="7"))
        self.assertIn("Logo Designer", self.titles(posted="30"))

    def test_sorting(self):
        response = self.client.get(self.url, {"sort": "title"})
        self.assertEqual([j.title for j in response.context["page_obj"]],
                         ["Django Developer", "Logo Designer", "No Salary Role"])
        response = self.client.get(self.url, {"sort": "salary_high"})
        order = [j.title for j in response.context["page_obj"]]
        self.assertEqual(order[:2], ["Django Developer", "Logo Designer"])
        self.assertEqual(order[-1], "No Salary Role")

    def test_invalid_sort_and_params_do_not_crash(self):
        self.assertEqual(self.client.get(self.url, {"sort": "id; DROP TABLE", "min_salary": "abc", "page": "zz"}).status_code, 200)

    def test_pagination_preserves_filters(self):
        for i in range(12):
            make_job(self.acme, self.python, title=f"Bulk {i}", location="Kochi")
        response = self.client.get(self.url, {"location": "kochi", "sort": "title"})
        self.assertTrue(response.context["page_obj"].has_next())
        self.assertContains(response, "location=kochi")
        self.assertContains(response, "sort=title")
        self.assertContains(response, "page=2")

    def test_empty_state_and_clear_all(self):
        response = self.client.get(self.url, {"q": "zzzzzz"})
        self.assertContains(response, "No jobs match your search")
        self.assertContains(response, "Clear all")

    def test_detail_visibility(self):
        self.assertEqual(self.client.get(reverse("jobs:detail", args=[self.a.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("jobs:detail", args=[self.draft.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("jobs:detail", args=[self.closed.pk])).status_code, 404)

    def test_company_recruiter_can_preview_own_draft_only(self):
        owner = make_recruiter(self.draft.company)
        other = make_recruiter()
        self.client.force_login(owner.user)
        self.assertEqual(self.client.get(reverse("jobs:detail", args=[self.draft.pk])).status_code, 200)
        self.client.force_login(other.user)
        self.assertEqual(self.client.get(reverse("jobs:detail", args=[self.draft.pk])).status_code, 404)


class RecruiterJobCrudTests(TestCase):
    def setUp(self):
        self.rec = make_recruiter()
        self.other = make_recruiter()
        self.category = make_category()
        self.client.force_login(self.rec.user)

    def payload(self, **extra):
        data = {
            "title": "New Role", "category": self.category.pk, "description": "Desc", "location": "Kochi",
            "job_type": "full_time", "work_mode": "hybrid", "minimum_salary": "100", "maximum_salary": "200",
            "experience_level": "mid", "required_skills": "Python", "education_requirement": "any",
            "application_deadline": (timezone.localdate() + timedelta(days=10)).isoformat(), "vacancies": 2,
        }
        data.update(extra)
        return data

    def test_create_draft_and_publish(self):
        self.client.post(reverse("jobs:create"), self.payload(action="draft"))
        job = Job.objects.get(title="New Role")
        self.assertEqual(job.status, Job.Status.DRAFT)
        self.assertEqual(job.company, self.rec.company)
        self.assertEqual(job.created_by, self.rec.user)
        self.client.post(reverse("jobs:publish", args=[job.pk]))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PUBLISHED)
        self.client.post(reverse("jobs:close", args=[job.pk]))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.CLOSED)

    def test_save_and_publish_in_one_step(self):
        self.client.post(reverse("jobs:create"), self.payload(action="publish"))
        self.assertEqual(Job.objects.get(title="New Role").status, Job.Status.PUBLISHED)

    def test_company_and_status_cannot_be_forged(self):
        self.client.post(reverse("jobs:create"), self.payload(action="draft", company=self.other.company.pk, status="published"))
        job = Job.objects.get(title="New Role")
        self.assertEqual(job.company, self.rec.company)
        self.assertEqual(job.status, Job.Status.DRAFT)

    def test_edit_own_job(self):
        job = make_job(self.rec.company, self.category)
        self.client.post(reverse("jobs:edit", args=[job.pk]), self.payload(title="Renamed"))
        job.refresh_from_db()
        self.assertEqual(job.title, "Renamed")

    def test_cannot_touch_other_company_jobs(self):
        job = make_job(self.other.company, self.category)
        self.assertEqual(self.client.get(reverse("jobs:edit", args=[job.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("jobs:edit", args=[job.pk]), self.payload()).status_code, 404)
        self.assertEqual(self.client.post(reverse("jobs:close", args=[job.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("jobs:delete", args=[job.pk])).status_code, 404)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PUBLISHED)

    def test_state_changes_reject_get(self):
        job = make_job(self.rec.company, self.category)
        self.assertEqual(self.client.get(reverse("jobs:close", args=[job.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse("jobs:publish", args=[job.pk])).status_code, 405)

    def test_delete_without_applications(self):
        job = make_job(self.rec.company, self.category)
        self.assertEqual(self.client.get(reverse("jobs:delete", args=[job.pk])).status_code, 200)
        self.client.post(reverse("jobs:delete", args=[job.pk]))
        self.assertFalse(Job.objects.filter(pk=job.pk).exists())

    def test_job_with_applications_is_protected(self):
        from core.testing import make_application
        job = make_job(self.rec.company, self.category)
        make_application(make_candidate(), job)
        self.client.post(reverse("jobs:delete", args=[job.pk]))
        self.assertTrue(Job.objects.filter(pk=job.pk).exists())

    def test_recruiter_category_create_and_duplicate_handling(self):
        url = reverse("jobs:category_create")
        r1 = self.client.post(url, {"name": "Cloud Engineering"})
        self.assertEqual(r1.status_code, 201)
        self.assertTrue(r1.json()["success"])
        self.assertFalse(r1.json()["existing"])
        r2 = self.client.post(url, {"name": "cloud engineering"})
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json()["existing"])
        self.assertEqual(self.client.post(url, {"name": "   "}).status_code, 400)
