from django.conf import settings
from django.db import models

from core.validators import UploadPath, validate_resume


class JobApplication(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        REVIEWING = "reviewing", "Reviewing"
        SHORTLISTED = "shortlisted", "Shortlisted"
        REJECTED = "rejected", "Rejected"
        ACCEPTED = "accepted", "Accepted"
        # Not a recruiter decision: set only by the candidate's own withdrawal.
        # Needed so withdrawing never deletes recruitment history.
        WITHDRAWN = "withdrawn", "Withdrawn"

    # Moves a recruiter may make. A rejected application can only be re-opened
    # to "Reviewing" (never straight to Accepted). Accepted/Withdrawn are final.
    RECRUITER_TRANSITIONS = {
        Status.SUBMITTED: {Status.REVIEWING, Status.SHORTLISTED, Status.REJECTED},
        Status.REVIEWING: {Status.SHORTLISTED, Status.REJECTED},
        Status.SHORTLISTED: {Status.REVIEWING, Status.ACCEPTED, Status.REJECTED},
        Status.REJECTED: {Status.REVIEWING},
        Status.ACCEPTED: set(),
        Status.WITHDRAWN: set(),
    }
    WITHDRAWABLE = {Status.SUBMITTED, Status.REVIEWING}

    candidate = models.ForeignKey(
        "candidates.CandidateProfile", on_delete=models.PROTECT, related_name="applications"
    )
    job = models.ForeignKey("jobs.Job", on_delete=models.PROTECT, related_name="applications")
    resume = models.FileField(
        upload_to=UploadPath("resumes"), blank=True, validators=[validate_resume],
        help_text="Snapshot of the resume used for this application.",
    )
    cover_letter = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-applied_at"]
        constraints = [
            models.UniqueConstraint(fields=["candidate", "job"], name="unique_application_per_job")
        ]
        indexes = [models.Index(fields=["status"])]

    def __str__(self):
        return f"{self.candidate} → {self.job.title}"

    def allowed_next_statuses(self):
        return self.RECRUITER_TRANSITIONS.get(self.status, set())

    @property
    def can_withdraw(self):
        return self.status in self.WITHDRAWABLE

    @property
    def is_final(self):
        return not self.allowed_next_statuses()


class SavedJob(models.Model):
    candidate = models.ForeignKey(
        "candidates.CandidateProfile", on_delete=models.CASCADE, related_name="saved_jobs"
    )
    job = models.ForeignKey("jobs.Job", on_delete=models.CASCADE, related_name="saved_by")
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-saved_at"]
        constraints = [
            models.UniqueConstraint(fields=["candidate", "job"], name="unique_saved_job")
        ]

    def __str__(self):
        return f"{self.candidate} saved {self.job.title}"


class ApplicationStatusHistory(models.Model):
    """Append-only audit trail. Rows cannot be edited or deleted via the ORM
    instance API, and the admin exposes them read-only."""

    application = models.ForeignKey(
        JobApplication, on_delete=models.PROTECT, related_name="status_history"
    )
    previous_status = models.CharField(
        max_length=20, choices=JobApplication.Status.choices, blank=True
    )
    new_status = models.CharField(max_length=20, choices=JobApplication.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="status_changes",
    )
    note = models.TextField(blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["changed_at", "id"]
        verbose_name_plural = "application status history"

    def __str__(self):
        return f"{self.application_id}: {self.previous_status or '—'} → {self.new_status}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("Status history records are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Status history records cannot be deleted.")
