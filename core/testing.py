"""Factories shared by the test suites (no third-party dependency)."""
import io
import zipfile
from datetime import timedelta
from itertools import count

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from applications.models import ApplicationStatusHistory, JobApplication
from candidates.models import CandidateProfile
from companies.models import Company, RecruiterProfile
from jobs.models import Job, JobCategory

User = get_user_model()
PASSWORD = "Str0ng-Test-Pass!"
_n = count(1)


def make_candidate(username=None, resume=False):
    n = next(_n)
    user = User.objects.create_user(username or f"cand{n}", f"cand{n}@example.com", PASSWORD)
    profile = CandidateProfile.objects.create(
        user=user, full_name=f"Candidate {n}", phone="9876543210", location="Kochi",
        skills="Python, SQL", education="B.Sc", experience_years=2,
    )
    if resume:
        profile.resume.save("cv.pdf", pdf_file(), save=True)
    return profile


def make_company(name=None):
    n = next(_n)
    return Company.objects.create(
        name=name or f"Company {n}", description="A fictional company.", location="Kochi"
    )


def make_recruiter(company=None, username=None):
    n = next(_n)
    company = company or make_company()
    user = User.objects.create_user(username or f"rec{n}", f"rec{n}@example.com", PASSWORD)
    return RecruiterProfile.objects.create(
        user=user, company=company, full_name=f"Recruiter {n}", job_title="Recruiter"
    )


def make_admin():
    n = next(_n)
    return User.objects.create_superuser(f"admin{n}", f"admin{n}@example.com", PASSWORD)


def make_category(name=None):
    n = next(_n)
    return JobCategory.objects.create(name=name or f"Category {n}")


def make_job(company=None, category=None, status=Job.Status.PUBLISHED, **kwargs):
    company = company or make_company()
    defaults = dict(
        company=company, category=category or make_category(), title="Python Developer",
        description="Build things.", location="Kochi", required_skills="Python",
        vacancies=1, status=status,
    )
    defaults.update(kwargs)
    return Job.objects.create(**defaults)


def make_application(candidate=None, job=None, status=JobApplication.Status.SUBMITTED):
    candidate = candidate or make_candidate()
    job = job or make_job()
    app = JobApplication.objects.create(candidate=candidate, job=job, cover_letter="x" * 40, status=status)
    ApplicationStatusHistory.objects.create(
        application=app, new_status=JobApplication.Status.SUBMITTED, changed_by=candidate.user
    )
    return app


def future(days=7):
    return timezone.now() + timedelta(days=days)


def pdf_file(name="cv.pdf", size=0):
    body = b"%PDF-1.4\n" + b"0" * max(size - 9, 100)
    return SimpleUploadedFile(name, body, content_type="application/pdf")


def docx_file(name="cv.docx"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document/>")
    return SimpleUploadedFile(name, buffer.getvalue())
