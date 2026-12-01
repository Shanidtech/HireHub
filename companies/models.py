from django.conf import settings
from django.db import models

from core.validators import UploadPath, validate_logo


class Company(models.Model):
    """An employer. Jobs and recruiters belong to a company.

    Policy: company names are unique (case-insensitive under the utf8mb4
    unicode collation). A recruiter registering with an existing name is
    rejected, so nobody can claim someone else's company.
    """

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField()
    website = models.URLField(blank=True)
    location = models.CharField(max_length=120)
    logo = models.ImageField(
        upload_to=UploadPath("company_logos"), blank=True, validators=[validate_logo]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "companies"

    def __str__(self):
        return self.name

    @property
    def initials(self):
        parts = [p for p in self.name.split() if p]
        return "".join(p[0] for p in parts[:2]).upper() or "?"


class RecruiterProfile(models.Model):
    """A recruiter belongs to exactly one company; a company may have many."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recruiter_profile"
    )
    company = models.ForeignKey(
        Company, on_delete=models.PROTECT, related_name="recruiters"
    )
    full_name = models.CharField(max_length=150)
    job_title = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.company})"
