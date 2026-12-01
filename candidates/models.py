from django.conf import settings
from django.core.validators import MaxValueValidator, RegexValidator
from django.db import models, transaction

from core.validators import (
    UploadPath,
    validate_external_url,
    validate_profile_picture,
    validate_resume,
)

phone_validator = RegexValidator(
    r"^\+?[0-9][0-9\s\-()]{6,18}$",
    "Enter a valid phone number (digits, spaces, dashes, optional leading +).",
)


class CandidateProfile(models.Model):
    """A job seeker. One-to-one with the built-in User.

    Deleting the User removes the profile, but the profile is PROTECTED by
    applications, so a candidate with history is deactivated, not deleted.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="candidate_profile"
    )
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, validators=[phone_validator])
    location = models.CharField(max_length=120)
    skills = models.TextField(help_text="Comma-separated, e.g. Python, SQL, Django")
    education = models.CharField(max_length=200)
    experience_years = models.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(60)], help_text="Total years of experience"
    )
    # Profile picture
    profile_picture = models.ImageField(
        upload_to=UploadPath("profile_pictures"),
        blank=True,
        validators=[validate_profile_picture],
        help_text="Optional. PNG or JPG, max 2 MB.",
    )
    # Professional links
    linkedin_url = models.URLField(
        max_length=255,
        blank=True,
        validators=[validate_external_url],
        help_text="Optional. e.g. https://linkedin.com/in/username",
    )
    github_url = models.URLField(
        max_length=255,
        blank=True,
        validators=[validate_external_url],
        help_text="Optional. e.g. https://github.com/username",
    )
    portfolio_url = models.URLField(
        max_length=255,
        blank=True,
        validators=[validate_external_url],
        help_text="Optional. e.g. https://myportfolio.com",
    )
    # Legacy resume field preserved for migration safety
    resume = models.FileField(
        upload_to=UploadPath("resumes"), blank=True, validators=[validate_resume]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name

    @property
    def skill_list(self):
        return [s.strip() for s in self.skills.split(",") if s.strip()]

    @property
    def initials(self):
        parts = [p for p in self.full_name.split() if p]
        return "".join(p[0] for p in parts[:2]).upper() or "?"

    def get_default_resume(self):
        """Returns the default resume or most recent resume if none marked default."""
        default_resume = self.resumes.filter(is_default=True).first()
        if not default_resume:
            default_resume = self.resumes.order_by("-created_at").first()
        return default_resume


class CandidateResume(models.Model):
    """Multiple resumes managed by a candidate."""

    candidate = models.ForeignKey(
        CandidateProfile, on_delete=models.CASCADE, related_name="resumes"
    )
    file = models.FileField(
        upload_to=UploadPath("resumes"), validators=[validate_resume]
    )
    display_name = models.CharField(
        max_length=150, help_text="e.g. Python Developer Resume"
    )
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        return f"{self.display_name} ({self.candidate.full_name})"

    @transaction.atomic
    def set_as_default(self):
        CandidateResume.objects.filter(candidate=self.candidate, is_default=True).exclude(
            pk=self.pk
        ).update(is_default=False)
        self.is_default = True
        self.save(update_fields=["is_default", "updated_at"])

    def save(self, *args, **kwargs):
        # If this is the only resume for this candidate, ensure it is default
        if self.is_default:
            with transaction.atomic():
                CandidateResume.objects.filter(
                    candidate=self.candidate, is_default=True
                ).exclude(pk=self.pk).update(is_default=False)
                super().save(*args, **kwargs)
        else:
            # If no other resume exists for this candidate, make it default
            if not self.pk and not CandidateResume.objects.filter(candidate=self.candidate).exists():
                self.is_default = True
            super().save(*args, **kwargs)

