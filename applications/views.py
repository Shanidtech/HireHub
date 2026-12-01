from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import (
    ROLE_ADMIN, ROLE_RECRUITER, candidate_required, get_role, recruiter_required,
)
from core.files import serve_private_file
from jobs.models import Job

from .forms import ApplicationForm, StatusUpdateForm
from .models import JobApplication
from .services import change_status, submit_application


# -------------------------------------------------------------------- candidate
@candidate_required
def apply(request, pk):
    candidate = request.user.candidate_profile
    job = get_object_or_404(Job.objects.select_related("company", "category"), pk=pk)

    if JobApplication.objects.filter(candidate=candidate, job=job).exists():
        messages.info(request, "You have already applied for this job.")
        return redirect("applications:my_applications")
    if not job.is_open:
        messages.error(request, "This job is no longer accepting applications.")
        return redirect("jobs:detail", pk=job.pk)

    form = ApplicationForm(request.POST or None, request.FILES or None, candidate=candidate)
    if request.method == "POST" and form.is_valid():
        try:
            uploaded_res = form.cleaned_data.get("upload_new_resume") or form.cleaned_data.get("resume")
            selected_res = form.cleaned_data.get("selected_resume")
            save_to_profile = form.cleaned_data.get("save_to_profile", False)
            make_default = form.cleaned_data.get("make_default", False)

            application = submit_application(
                candidate=candidate,
                job=job,
                cover_letter=form.cleaned_data["cover_letter"],
                uploaded_resume=uploaded_res,
                selected_resume=selected_res,
                save_to_profile=save_to_profile,
                make_default=make_default,
            )
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, f"Your application for “{job.title}” was submitted.")
            return redirect("applications:my_application_detail", pk=application.pk)
    return render(request, "candidate/apply.html", {"form": form, "job": job, "candidate": candidate})


@candidate_required
def my_applications(request):
    candidate = request.user.candidate_profile
    applications = candidate.applications.select_related("job", "job__company")
    status = request.GET.get("status", "")
    if status in JobApplication.Status.values:
        applications = applications.filter(status=status)
    page = Paginator(applications, 10).get_page(request.GET.get("page"))
    return render(request, "candidate/applications.html", {
        "page_obj": page, "status": status, "statuses": JobApplication.Status.choices,
    })


def _own_application_or_404(request, pk):
    return get_object_or_404(
        JobApplication.objects.select_related("job", "job__company", "candidate"),
        pk=pk, candidate=request.user.candidate_profile,
    )


@candidate_required
def my_application_detail(request, pk):
    application = _own_application_or_404(request, pk)
    return render(request, "candidate/application_detail.html", {
        "application": application,
        "history": application.status_history.select_related("changed_by"),
        "interviews": application.interviews.all(),
    })


@candidate_required
@require_POST
def withdraw(request, pk):
    application = _own_application_or_404(request, pk)
    try:
        change_status(
            application, JobApplication.Status.WITHDRAWN, request.user,
            "Withdrawn by candidate.", by_candidate=True,
        )
        messages.success(request, "Your application was withdrawn.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("applications:my_application_detail", pk=application.pk)


# ------------------------------------------------------------ shared: resume file
def resume_download(request, pk):
    """Application resume: the applicant, the job's company recruiters, or admin."""
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login
        return redirect_to_login(request.get_full_path())
    application = get_object_or_404(
        JobApplication.objects.select_related("candidate", "job"), pk=pk
    )
    role = get_role(request.user)
    allowed = (
        role == ROLE_ADMIN
        or (application.candidate.user_id == request.user.pk)
        or (role == ROLE_RECRUITER
            and application.job.company_id == request.user.recruiter_profile.company_id)
    )
    if not allowed:
        raise PermissionDenied
    return serve_private_file(application.resume, f"{application.candidate.full_name}-resume")


# --------------------------------------------------------------------- recruiter
def _company_applications(request):
    """Applications are scoped to jobs owned by the recruiter's company."""
    return JobApplication.objects.filter(job__company=request.user.recruiter_profile.company)


@recruiter_required
def recruiter_list(request):
    company = request.user.recruiter_profile.company
    applications = _company_applications(request).select_related("candidate", "job")
    status = request.GET.get("status", "")
    job_id = request.GET.get("job", "")
    q = request.GET.get("q", "").strip()
    if status in JobApplication.Status.values:
        applications = applications.filter(status=status)
    if job_id.isdigit():
        applications = applications.filter(job_id=int(job_id))
    if q:
        applications = applications.filter(
            Q(candidate__full_name__icontains=q) | Q(candidate__skills__icontains=q)
            | Q(job__title__icontains=q)
        )
    page = Paginator(applications, 15).get_page(request.GET.get("page"))
    return render(request, "recruiter/applicants.html", {
        "page_obj": page,
        "status": status, "job_id": job_id, "q": q,
        "statuses": JobApplication.Status.choices,
        "company_jobs": Job.objects.filter(company=company).order_by("title"),
    })


def _company_application_or_404(request, pk):
    return get_object_or_404(
        _company_applications(request).select_related("candidate", "candidate__user", "job", "job__company"),
        pk=pk,
    )


@recruiter_required
def recruiter_detail(request, pk):
    application = _company_application_or_404(request, pk)
    return render(request, "recruiter/application_detail.html", {
        "application": application,
        "status_form": StatusUpdateForm(application=application),
        "history": application.status_history.select_related("changed_by"),
        "interviews": application.interviews.all(),
    })


@recruiter_required
@require_POST
def update_status(request, pk):
    application = _company_application_or_404(request, pk)
    form = StatusUpdateForm(request.POST, application=application)
    if form.is_valid():
        try:
            _, changed = change_status(
                application, form.cleaned_data["new_status"], request.user, form.cleaned_data["note"]
            )
            if changed:
                messages.success(request, "Application status updated.")
            else:
                messages.info(request, "The status was not changed.")
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
    else:
        messages.error(request, "Choose a valid status. " + " ".join(
            e for errs in form.errors.values() for e in errs))
    return redirect("applications:recruiter_detail", pk=application.pk)
