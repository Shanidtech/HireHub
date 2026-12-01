from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify


class JobCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "job categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "category"
            slug, n = base, 2
            while JobCategory.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)


class JobQuerySet(models.QuerySet):
    def open(self):
        """Published jobs whose deadline (if any) has not passed."""
        today = timezone.localdate()
        return self.filter(status=Job.Status.PUBLISHED).filter(
            Q(application_deadline__isnull=True) | Q(application_deadline__gte=today)
        )


class Job(models.Model):
    class JobType(models.TextChoices):
        FULL_TIME = "full_time", "Full-time"
        PART_TIME = "part_time", "Part-time"
        INTERNSHIP = "internship", "Internship"
        FREELANCE = "freelance", "Freelance"

    class WorkMode(models.TextChoices):
        ONSITE = "onsite", "Onsite"
        REMOTE = "remote", "Remote"
        HYBRID = "hybrid", "Hybrid"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"

    class ExperienceLevel(models.TextChoices):
        ENTRY = "entry", "Entry level"
        MID = "mid", "Mid level"
        SENIOR = "senior", "Senior level"
        LEAD = "lead", "Lead / Manager"

    class Education(models.TextChoices):
        ANY = "any", "No specific requirement"
        HIGH_SCHOOL = "high_school", "High school"
        DIPLOMA = "diploma", "Diploma"
        BACHELORS = "bachelors", "Bachelor's degree"
        MASTERS = "masters", "Master's degree"
        DOCTORATE = "doctorate", "Doctorate"

    # Allowed status moves (enforced in JobForm and the publish/close views).
    TRANSITIONS = {
        Status.DRAFT: {Status.PUBLISHED, Status.CLOSED},
        Status.PUBLISHED: {Status.CLOSED},
        Status.CLOSED: {Status.PUBLISHED},
    }

    company = models.ForeignKey("companies.Company", on_delete=models.PROTECT, related_name="jobs")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="created_jobs",
    )
    category = models.ForeignKey(JobCategory, on_delete=models.PROTECT, related_name="jobs")
    title = models.CharField(max_length=180)
    description = models.TextField()
    location = models.CharField(max_length=120)
    job_type = models.CharField(max_length=20, choices=JobType.choices, default=JobType.FULL_TIME)
    work_mode = models.CharField(max_length=20, choices=WorkMode.choices, default=WorkMode.ONSITE)
    minimum_salary = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    maximum_salary = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    experience_level = models.CharField(
        max_length=20, choices=ExperienceLevel.choices, default=ExperienceLevel.ENTRY
    )
    required_skills = models.TextField(help_text="Comma-separated list of skills")
    education_requirement = models.CharField(
        max_length=20, choices=Education.choices, default=Education.ANY
    )
    application_deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    vacancies = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = JobQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-published_at"]),
            models.Index(fields=["location"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(minimum_salary__isnull=True)
                | Q(maximum_salary__isnull=True)
                | Q(minimum_salary__lte=models.F("maximum_salary")),
                name="job_salary_range_valid",
            ),
            models.CheckConstraint(condition=Q(vacancies__gte=1), name="job_vacancies_positive"),
        ]

    def __str__(self):
        return f"{self.title} @ {self.company}"

    def save(self, *args, **kwargs):
        # Stamp the publication time whenever a job is (or becomes) published.
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"published_at"}
        super().save(*args, **kwargs)

    def clean(self):
        errors = {}
        if (
            self.minimum_salary is not None
            and self.maximum_salary is not None
            and self.minimum_salary > self.maximum_salary
        ):
            errors["maximum_salary"] = "Maximum salary cannot be lower than minimum salary."
        if self.vacancies is not None and self.vacancies < 1:
            errors["vacancies"] = "At least one vacancy is required."
        if errors:
            raise ValidationError(errors)

    @property
    def is_deadline_passed(self):
        return bool(self.application_deadline and self.application_deadline < timezone.localdate())

    @property
    def is_open(self):
        return self.status == self.Status.PUBLISHED and not self.is_deadline_passed

    @property
    def skill_list(self):
        return [s.strip() for s in self.required_skills.split(",") if s.strip()]

    @property
    def salary_display(self):
        lo, hi = self.minimum_salary, self.maximum_salary
        fmt = lambda v: f"{v:,.0f}"
        if lo is not None and hi is not None:
            return f"{fmt(lo)} – {fmt(hi)}"
        if lo is not None:
            return f"From {fmt(lo)}"
        if hi is not None:
            return f"Up to {fmt(hi)}"
        return "Not disclosed"

    def can_transition_to(self, new_status):
        return new_status in self.TRANSITIONS.get(self.status, set())

    def transition_to(self, new_status):
        """Change status via the allowed-transition table. Returns True if changed."""
        if new_status == self.status:
            return False
        if not self.can_transition_to(new_status):
            raise ValidationError(
                f"A {self.get_status_display().lower()} job cannot be set to {new_status}."
            )
        if new_status == self.Status.PUBLISHED:
            if self.is_deadline_passed:
                raise ValidationError("Cannot publish a job whose deadline has passed.")
            self.published_at = timezone.now()
        self.status = new_status
        self.save(update_fields=["status", "published_at", "updated_at"])
        return True
