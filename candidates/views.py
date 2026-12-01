import mimetypes

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.permissions import (
    ROLE_ADMIN, ROLE_RECRUITER, candidate_required, get_role,
)
from applications.models import SavedJob
from core.files import serve_private_file
from jobs.models import Job

from .forms import (
    CandidateProfileForm,
    ResumeRenameForm,
    ResumeUploadForm,
)
from .models import CandidateProfile, CandidateResume


@candidate_required
def profile(request):
    candidate = request.user.candidate_profile
    form = CandidateProfileForm(request.POST or None, request.FILES or None, instance=candidate)
    if request.method == "POST" and form.is_valid():
        old_pic = CandidateProfile.objects.get(pk=candidate.pk).profile_picture.name
        form.save()
        if old_pic and old_pic != candidate.profile_picture.name:
            candidate.profile_picture.storage.delete(old_pic)
        messages.success(request, "Your profile was updated.")
        return redirect("candidates:profile")
    return render(request, "candidate/profile.html", {"form": form, "candidate": candidate})


def profile_picture(request, pk):
    """Serve candidate profile picture to owner, admin, or an authorized company recruiter."""
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login
        return redirect_to_login(request.get_full_path())
    candidate = get_object_or_404(CandidateProfile, pk=pk)
    if not _may_download_profile_resume(request.user, candidate):
        raise PermissionDenied
    if not candidate.profile_picture:
        raise Http404("No profile picture")
    try:
        handle = candidate.profile_picture.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("No profile picture")
    content_type = mimetypes.guess_type(candidate.profile_picture.name)[0] or "image/png"
    response = FileResponse(handle, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


@candidate_required
def resume(request):
    """Multi-resume management: list, upload new resume."""
    candidate = request.user.candidate_profile
    upload_form = ResumeUploadForm(request.POST or None, request.FILES or None)

    if request.method == "POST":
        if upload_form.is_valid():
            resume_obj = upload_form.save(commit=False)
            resume_obj.candidate = candidate
            make_default = upload_form.cleaned_data.get("make_default", False)
            if make_default or not candidate.resumes.exists():
                resume_obj.is_default = True
            resume_obj.save()
            # Also keep candidate.resume updated for backwards compatibility
            if resume_obj.is_default:
                candidate.resume = resume_obj.file
                candidate.save(update_fields=["resume"])
            messages.success(request, f"Resume “{resume_obj.display_name}” uploaded successfully.")
            return redirect("candidates:resume")

    resumes = candidate.resumes.all().order_by("-is_default", "-created_at")
    return render(
        request,
        "candidate/resume.html",
        {
            "upload_form": upload_form,
            "resumes": resumes,
            "candidate": candidate,
        },
    )


@candidate_required
@require_POST
def resume_set_default(request, pk):
    """Set a specific resume as the candidate's default."""
    candidate = request.user.candidate_profile
    resume_obj = get_object_or_404(CandidateResume, pk=pk, candidate=candidate)
    resume_obj.set_as_default()
    candidate.resume = resume_obj.file
    candidate.save(update_fields=["resume"])
    messages.success(request, f"“{resume_obj.display_name}” is now your default resume.")
    return redirect("candidates:resume")


@candidate_required
@require_POST
def resume_rename(request, pk):
    """Rename a resume's display name."""
    candidate = request.user.candidate_profile
    resume_obj = get_object_or_404(CandidateResume, pk=pk, candidate=candidate)
    form = ResumeRenameForm(request.POST, instance=resume_obj)
    if form.is_valid():
        form.save()
        messages.success(request, f"Resume renamed to “{resume_obj.display_name}”.")
    else:
        messages.error(request, "Failed to rename resume. Please provide a valid name.")
    return redirect("candidates:resume")


@candidate_required
@require_POST
def resume_delete(request, pk):
    """Delete a saved resume. Note: historical job applications retain their own snapshot."""
    candidate = request.user.candidate_profile
    resume_obj = get_object_or_404(CandidateResume, pk=pk, candidate=candidate)
    display_name = resume_obj.display_name
    was_default = resume_obj.is_default

    # Delete record and file
    file_name = resume_obj.file.name
    resume_obj.delete()
    if file_name:
        resume_obj.file.storage.delete(file_name)

    # If deleted resume was default, assign a new default if any resumes remain
    if was_default:
        new_default = candidate.resumes.order_by("-created_at").first()
        if new_default:
            new_default.is_default = True
            new_default.save(update_fields=["is_default", "updated_at"])
            candidate.resume = new_default.file
        else:
            candidate.resume = ""
        candidate.save(update_fields=["resume"])

    messages.success(request, f"Resume “{display_name}” was deleted.")
    return redirect("candidates:resume")


@candidate_required
def candidate_resume_download(request, pk):
    """Download a specific candidate resume (candidate only)."""
    candidate = request.user.candidate_profile
    resume_obj = get_object_or_404(CandidateResume, pk=pk, candidate=candidate)
    safe_name = f"{candidate.full_name}-{resume_obj.display_name}"
    return serve_private_file(resume_obj.file, safe_name)


# Legacy remove endpoint maintained for safety
@candidate_required
@require_POST
def resume_remove(request):
    candidate = request.user.candidate_profile
    if candidate.resume:
        file_name = candidate.resume.name
        referenced = candidate.resumes.filter(file=file_name).exists()
        candidate.resume = ""
        candidate.save(update_fields=["resume"])
        if file_name and not referenced:
            candidate.resume.storage.delete(file_name)
        messages.success(request, "Your profile resume was removed.")
    return redirect("candidates:resume")


def _may_download_profile_resume(user, candidate):
    role = get_role(user)
    if role == ROLE_ADMIN:
        return True
    if user.is_authenticated and candidate.user_id == user.pk:
        return True
    if role == ROLE_RECRUITER:
        return candidate.applications.filter(
            job__company=user.recruiter_profile.company
        ).exists()
    return False


def resume_download(request, pk):
    """Permission-checked download. Owner, admin, or a recruiter whose company
    received an application from this candidate. Everyone else gets 404/403."""
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login
        return redirect_to_login(request.get_full_path())
    candidate = get_object_or_404(CandidateProfile, pk=pk)
    if not _may_download_profile_resume(request.user, candidate):
        raise PermissionDenied
    resume_to_serve = candidate.resume
    if not resume_to_serve:
        default_resume = candidate.get_default_resume()
        if default_resume:
            resume_to_serve = default_resume.file
    if not resume_to_serve:
        raise Http404("No resume found")
    return serve_private_file(resume_to_serve, f"{candidate.full_name}-resume")


@candidate_required
def saved_jobs(request):
    candidate = request.user.candidate_profile
    saved = candidate.saved_jobs.select_related("job", "job__company", "job__category")
    page = Paginator(saved, 10).get_page(request.GET.get("page"))
    return render(request, "candidate/saved_jobs.html", {"page_obj": page})


@candidate_required
@require_POST
def toggle_save(request, pk):
    """Save or unsave a job. Saving requires an open job; unsaving always works."""
    candidate = request.user.candidate_profile
    job = get_object_or_404(Job, pk=pk)
    existing = SavedJob.objects.filter(candidate=candidate, job=job)
    if existing.exists():
        existing.delete()
        messages.info(request, "Job removed from your saved list.")
    elif job.is_open:
        SavedJob.objects.get_or_create(candidate=candidate, job=job)
        messages.success(request, "Job saved.")
    else:
        messages.error(request, "This job is no longer open, so it can't be saved.")

    target = request.POST.get("next", "")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(target)
    return redirect("jobs:detail", pk=job.pk)

