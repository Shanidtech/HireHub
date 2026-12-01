"""Business logic for applications, kept out of views to avoid duplication."""
import os

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction

from candidates.models import CandidateResume

from .models import ApplicationStatusHistory, JobApplication


def _copy_file_snapshot(file_field):
    """Snapshot a file field so that later edits/deletions do not affect historical applications."""
    try:
        file_field.open("rb")
        try:
            data = file_field.read()
        finally:
            file_field.close()
    except (FileNotFoundError, OSError):
        return None
    return ContentFile(data, name=file_field.name)


def _copy_profile_resume(candidate):
    """Snapshot the candidate's profile resume so later profile edits do not
    change what the recruiter sees for an existing application."""
    if candidate.resume:
        snapshot = _copy_file_snapshot(candidate.resume)
        if snapshot is not None:
            return snapshot
    default_res = candidate.get_default_resume()
    if default_res:
        return _copy_file_snapshot(default_res.file)
    return None


@transaction.atomic
def submit_application(
    candidate,
    job,
    cover_letter,
    uploaded_resume=None,
    selected_resume=None,
    save_to_profile=False,
    make_default=False,
):
    """Create an application plus its initial history row, atomically.

    Guarantees:
    - Snapshot of resume is stored in JobApplication.resume.
    - If a new resume is uploaded and save_to_profile is True, saves to CandidateResume.
    - If make_default is True, sets the new resume as candidate's default.
    - Deleting or changing candidate's saved resumes never breaks historical applications.
    """
    from jobs.models import Job

    job = Job.objects.select_for_update().get(pk=job.pk)
    if not job.is_open:
        raise ValidationError("This job is not open for applications.")
    if JobApplication.objects.filter(candidate=candidate, job=job).exists():
        raise ValidationError("You have already applied for this job.")

    resume_file = None

    # Scenario 1: Candidate uploaded a new file during application
    if uploaded_resume:
        resume_file = uploaded_resume
        if save_to_profile:
            base, _ = os.path.splitext(uploaded_resume.name)
            name = base.replace("_", " ").replace("-", " ").title()[:150] or f"Resume ({job.title})"
            saved_resume_obj = CandidateResume.objects.create(
                candidate=candidate,
                file=uploaded_resume,
                display_name=name,
                is_default=make_default or not candidate.resumes.exists(),
            )
            if make_default or not candidate.resume:
                candidate.resume = saved_resume_obj.file
                candidate.save(update_fields=["resume"])
            # Snapshot the saved file
            resume_file = _copy_file_snapshot(saved_resume_obj.file)

    # Scenario 2: Candidate selected an existing saved resume
    elif selected_resume:
        if selected_resume.candidate_id != candidate.pk:
            raise ValidationError("You cannot select another candidate's resume.")
        resume_file = _copy_file_snapshot(selected_resume.file)
        if resume_file is None:
            raise ValidationError("The selected resume file is missing. Please upload a new resume.")

    # Scenario 3: Fallback to profile default resume or legacy resume field
    elif candidate.resume or candidate.get_default_resume():
        resume_file = _copy_profile_resume(candidate)

    if resume_file is None:
        raise ValidationError("Upload a resume or select one from your saved resumes before applying.")

    application = JobApplication(candidate=candidate, job=job, cover_letter=cover_letter)
    application.resume.save(resume_file.name, resume_file, save=False)
    try:
        with transaction.atomic():
            application.save()
    except IntegrityError:
        raise ValidationError("You have already applied for this job.")

    ApplicationStatusHistory.objects.create(
        application=application,
        previous_status="",
        new_status=JobApplication.Status.SUBMITTED,
        changed_by=candidate.user,
        note="Application submitted.",
    )
    return application



@transaction.atomic
def change_status(application, new_status, user, note="", *, by_candidate=False):
    """Move an application to a new status and record history.

    * No-op (and no history row) when the status is unchanged.
    * Recruiters follow RECRUITER_TRANSITIONS.
    * Candidates may only withdraw (Submitted/Reviewing -> Withdrawn).
    """
    application = JobApplication.objects.select_for_update().get(pk=application.pk)
    old = application.status
    if new_status == old:
        return application, False

    if by_candidate:
        if new_status != JobApplication.Status.WITHDRAWN or old not in JobApplication.WITHDRAWABLE:
            raise ValidationError("This application can no longer be withdrawn.")
    else:
        if new_status not in application.allowed_next_statuses():
            raise ValidationError(
                f"An application that is {application.get_status_display().lower()} "
                f"cannot be moved to {JobApplication.Status(new_status).label.lower()}."
            )

    application.status = new_status
    application.save(update_fields=["status", "updated_at"])
    ApplicationStatusHistory.objects.create(
        application=application, previous_status=old, new_status=new_status,
        changed_by=user, note=note.strip(),
    )
    return application, True
