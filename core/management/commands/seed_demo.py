"""Create fictional demonstration data. Safe to run repeatedly.

    python manage.py seed_demo
    python manage.py seed_demo --password "Choose-A-Strong-One-1"

Every record is fictional. Demo account passwords are NOT stored in the source
code: pass --password, or a random one is generated and printed once.
"""
import secrets
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from applications.models import ApplicationStatusHistory, JobApplication, SavedJob
from candidates.models import CandidateProfile
from companies.models import Company, RecruiterProfile
from interviews.models import Interview
from jobs.models import Job, JobCategory

User = get_user_model()

CATEGORIES = [
    ("Software Development", "Engineering roles across web, mobile and backend."),
    ("Data & Analytics", "Data science, analysis and business intelligence."),
    ("Design", "Product, UX and visual design."),
    ("Marketing", "Brand, content and growth marketing."),
    ("Sales", "Business development and account management."),
    ("Human Resources", "Recruiting, people operations and culture."),
    ("Finance", "Accounting, audit and financial planning."),
    ("Customer Support", "Service, success and technical support."),
]

COMPANIES = [
    {"name": "Northwind Labs", "location": "Bengaluru", "website": "https://example.com/northwind",
     "description": "Northwind Labs builds logistics software for small and mid-sized shippers.",
     "recruiter": ("demo_recruiter_northwind", "Asha Menon", "Talent Lead", "asha.menon@example.com")},
    {"name": "Bluepine Analytics", "location": "Kochi", "website": "https://example.com/bluepine",
     "description": "Bluepine Analytics turns retail data into clear weekly decisions.",
     "recruiter": ("demo_recruiter_bluepine", "Rahul Nair", "HR Manager", "rahul.nair@example.com")},
    {"name": "Harbor & Co", "location": "Chennai", "website": "",
     "description": "Harbor & Co is a boutique studio for brand, packaging and campaign design.",
     "recruiter": ("demo_recruiter_harbor", "Meera Iyer", "People Partner", "meera.iyer@example.com")},
]

# (company, title, category, location, type, mode, min, max, level, skills, education, days_left, vacancies, status)
JOBS = [
    ("Northwind Labs", "Backend Developer (Python)", "Software Development", "Bengaluru", "full_time", "hybrid", 900000, 1500000, "mid", "Python, Django, MySQL, REST", "bachelors", 30, 2, "published"),
    ("Northwind Labs", "Frontend Engineer", "Software Development", "Remote", "full_time", "remote", 800000, 1300000, "mid", "JavaScript, HTML, CSS, Accessibility", "bachelors", 25, 1, "published"),
    ("Northwind Labs", "QA Intern", "Software Development", "Bengaluru", "internship", "onsite", 180000, 240000, "entry", "Testing, Python, Attention to detail", "any", 15, 3, "published"),
    ("Northwind Labs", "Engineering Manager", "Software Development", "Bengaluru", "full_time", "hybrid", 2400000, 3200000, "lead", "Leadership, Architecture, Hiring", "bachelors", 40, 1, "draft"),
    ("Bluepine Analytics", "Data Analyst", "Data & Analytics", "Kochi", "full_time", "onsite", 600000, 1000000, "entry", "SQL, Excel, Power BI, Statistics", "bachelors", 20, 2, "published"),
    ("Bluepine Analytics", "Machine Learning Engineer", "Data & Analytics", "Remote", "full_time", "remote", 1400000, 2200000, "senior", "Python, scikit-learn, MLOps", "masters", 35, 1, "published"),
    ("Bluepine Analytics", "Part-time Data Entry Associate", "Data & Analytics", "Kochi", "part_time", "onsite", 150000, 220000, "entry", "Typing, Accuracy, Excel", "high_school", 10, 4, "published"),
    ("Bluepine Analytics", "Business Intelligence Lead", "Data & Analytics", "Kochi", "full_time", "hybrid", None, None, "lead", "BI, Stakeholder management, SQL", "bachelors", -5, 1, "closed"),
    ("Harbor & Co", "Senior Brand Designer", "Design", "Chennai", "full_time", "onsite", 1000000, 1600000, "senior", "Branding, Figma, Typography", "diploma", 28, 1, "published"),
    ("Harbor & Co", "UX Design Freelancer", "Design", "Remote", "freelance", "remote", 400000, 700000, "mid", "UX research, Prototyping, Figma", "any", 18, 2, "published"),
    ("Harbor & Co", "Content Marketing Executive", "Marketing", "Chennai", "full_time", "hybrid", 450000, 750000, "entry", "Copywriting, SEO, Social media", "bachelors", 22, 1, "published"),
    ("Harbor & Co", "Customer Support Associate", "Customer Support", "Chennai", "full_time", "onsite", 300000, 420000, "entry", "Communication, Empathy, CRM tools", "high_school", 12, 3, "published"),
]

CANDIDATES = [
    ("demo_candidate_anil", "Anil Varma", "anil.varma@example.com", "9876500001", "Thrissur", "Python, Django, SQL, HTML", "B.Tech Computer Science", 3),
    ("demo_candidate_sneha", "Sneha Pillai", "sneha.pillai@example.com", "9876500002", "Kochi", "SQL, Excel, Power BI, Statistics", "B.Sc Statistics", 1),
    ("demo_candidate_farhan", "Farhan Ali", "farhan.ali@example.com", "9876500003", "Chennai", "Figma, Branding, Typography", "Diploma in Design", 5),
]


class Command(BaseCommand):
    help = "Create fictional categories, companies, jobs, candidates and applications (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--password", help="Password for newly created demo accounts.")

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"] or secrets.token_urlsafe(12)
        created_accounts = []
        today = timezone.localdate()

        categories = {}
        for name, description in CATEGORIES:
            cat, _ = JobCategory.objects.get_or_create(name=name, defaults={"description": description})
            categories[name] = cat

        companies, recruiters = {}, {}
        for spec in COMPANIES:
            company, _ = Company.objects.get_or_create(
                name=spec["name"],
                defaults={"description": spec["description"], "website": spec["website"], "location": spec["location"]},
            )
            companies[spec["name"]] = company
            username, full_name, job_title, email = spec["recruiter"]
            user, made = User.objects.get_or_create(username=username, defaults={"email": email})
            if made:
                user.set_password(password)
                user.save()
                created_accounts.append(username)
            RecruiterProfile.objects.get_or_create(
                user=user, defaults={"company": company, "full_name": full_name, "job_title": job_title}
            )
            recruiters[spec["name"]] = user

        jobs = []
        for (company, title, category, location, jtype, mode, lo, hi, level, skills, edu, days, vacancies, status) in JOBS:
            job, made = Job.objects.get_or_create(
                company=companies[company], title=title,
                defaults={
                    "created_by": recruiters[company], "category": categories[category], "location": location,
                    "description": f"{title} at {company}.\n\nYou will work with a small, friendly team, own meaningful "
                                   f"projects from start to finish and grow with the company. (Fictional demo posting.)",
                    "job_type": jtype, "work_mode": mode,
                    "minimum_salary": Decimal(lo) if lo else None, "maximum_salary": Decimal(hi) if hi else None,
                    "experience_level": level, "required_skills": skills, "education_requirement": edu,
                    "application_deadline": today + timedelta(days=days), "vacancies": vacancies,
                    "status": status,
                },
            )
            if made and status == "published":
                Job.objects.filter(pk=job.pk).update(
                    published_at=timezone.now() - timedelta(days=len(jobs) % 12)
                )
            jobs.append(job)

        candidates = []
        for username, full_name, email, phone, location, skills, education, years in CANDIDATES:
            user, made = User.objects.get_or_create(username=username, defaults={"email": email})
            if made:
                user.set_password(password)
                user.save()
                created_accounts.append(username)
            candidate, _ = CandidateProfile.objects.get_or_create(
                user=user,
                defaults={"full_name": full_name, "phone": phone, "location": location, "skills": skills,
                          "education": education, "experience_years": years},
            )
            candidates.append(candidate)

        def ensure_application(candidate, job_title, status, note):
            job = next(j for j in jobs if j.title == job_title)
            app, made = JobApplication.objects.get_or_create(
                candidate=candidate, job=job,
                defaults={"cover_letter": f"I would love to join {job.company.name} as {job.title}. "
                                          f"My background fits the role well. (Fictional demo application.)"},
            )
            if made:
                ApplicationStatusHistory.objects.create(
                    application=app, new_status="submitted", changed_by=candidate.user, note="Application submitted.")
                if status != "submitted":
                    app.status = status
                    app.save(update_fields=["status", "updated_at"])
                    ApplicationStatusHistory.objects.create(
                        application=app, previous_status="submitted", new_status=status,
                        changed_by=recruiters[job.company.name], note=note)
            return app

        anil, sneha, farhan = candidates
        a1 = ensure_application(anil, "Backend Developer (Python)", "shortlisted", "Strong Django portfolio.")
        ensure_application(anil, "Frontend Engineer", "reviewing", "Reviewing alongside other applicants.")
        ensure_application(sneha, "Data Analyst", "submitted", "")
        ensure_application(sneha, "Part-time Data Entry Associate", "rejected", "Over-qualified for this role.")
        a5 = ensure_application(farhan, "Senior Brand Designer", "shortlisted", "Excellent portfolio.")

        for app, mode, link, location in ((a1, "online", "https://meet.example.com/northwind-demo", ""),
                                          (a5, "offline", "", "Harbor & Co studio, Chennai")):
            if not app.interviews.exists():
                Interview.objects.create(
                    application=app, scheduled_by=recruiters[app.job.company.name],
                    scheduled_at=timezone.now() + timedelta(days=5, hours=2), mode=mode,
                    meeting_link=link, location=location, notes="Fictional demo interview.")

        SavedJob.objects.get_or_create(candidate=sneha, job=next(j for j in jobs if j.title == "Machine Learning Engineer"))
        SavedJob.objects.get_or_create(candidate=anil, job=next(j for j in jobs if j.title == "QA Intern"))

        self.stdout.write(self.style.SUCCESS("Demo data is ready."))
        if created_accounts:
            self.stdout.write("New demo accounts (shared password shown once):")
            for name in created_accounts:
                self.stdout.write(f"  {name}")
            self.stdout.write(f"  password: {password}")
        else:
            self.stdout.write("All demo accounts already existed; passwords were left unchanged.")
