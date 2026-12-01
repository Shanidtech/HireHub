from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.http import JsonResponse

from accounts.permissions import (
    ROLE_ADMIN, ROLE_CANDIDATE, ROLE_RECRUITER, get_role, recruiter_required,
)

from .forms import JobFilterForm, JobForm
from .models import Job, JobCategory

PAGE_SIZE = 10


# --------------------------------------------------------------------------- public
def home(request):
    today = timezone.localdate()
    open_filter = Q(jobs__status=Job.Status.PUBLISHED) & (
        Q(jobs__application_deadline__isnull=True) | Q(jobs__application_deadline__gte=today)
    )
    categories = (
        JobCategory.objects.annotate(open_count=Count("jobs", filter=open_filter))
        .filter(open_count__gt=0)
        .order_by("-open_count", "name")[:8]
    )
    open_jobs = Job.objects.open()
    latest = open_jobs.select_related("company", "category").order_by("-published_at", "-id")[:6]
    context = {
        "form": JobFilterForm(),
        "categories": categories,
        "latest_jobs": latest,
        "open_job_count": open_jobs.count(),
        "hiring_company_count": open_jobs.values("company").distinct().count(),
    }
    return render(request, "public/home.html", context)


def job_list(request):
    form = JobFilterForm(request.GET or None)
    form.is_valid()  # invalid fields are dropped from cleaned_data
    queryset = form.apply(Job.objects.open().select_related("company", "category"))
    page = Paginator(queryset, PAGE_SIZE).get_page(request.GET.get("page"))

    return render(request, "public/job_list.html", {
        "form": form,
        "page_obj": page,
        "total": page.paginator.count,
        "has_filters": form.has_active_filters(),
    })


def _can_view_job(request, job):
    """Open jobs are public. Anything else is visible only to people with a
    legitimate relationship to it (own company, admin, or an applicant)."""
    if job.is_open:
        return True
    role = get_role(request.user)
    if role == ROLE_ADMIN:
        return True
    if role == ROLE_RECRUITER:
        return request.user.recruiter_profile.company_id == job.company_id
    if role == ROLE_CANDIDATE:
        profile = request.user.candidate_profile
        return job.applications.filter(candidate=profile).exists() or job.saved_by.filter(
            candidate=profile
        ).exists()
    return False


def job_detail(request, pk):
    job = get_object_or_404(Job.objects.select_related("company", "category"), pk=pk)
    if not _can_view_job(request, job):
        raise Http404("Job not found")

    role = get_role(request.user)
    already_applied = is_saved = False
    if role == ROLE_CANDIDATE:
        profile = request.user.candidate_profile
        already_applied = job.applications.filter(candidate=profile).exists()
        is_saved = job.saved_by.filter(candidate=profile).exists()
    return render(request, "public/job_detail.html", {
        "job": job,
        "already_applied": already_applied,
        "is_saved": is_saved,
        "can_apply": role == ROLE_CANDIDATE and job.is_open and not already_applied,
        "preview": not job.is_open,
    })


# ----------------------------------------------------------------- recruiter CRUD
def _company_jobs(request):
    """Every recruiter query is scoped to the recruiter's own company."""
    return Job.objects.filter(company=request.user.recruiter_profile.company)


def _own_job_or_404(request, pk):
    return get_object_or_404(_company_jobs(request).select_related("company", "category"), pk=pk)


@recruiter_required
def recruiter_job_list(request):
    jobs = (
        _company_jobs(request)
        .select_related("category")
        .annotate(application_count=Count("applications", distinct=True))
        .order_by("-created_at", "-id")
    )
    status = request.GET.get("status", "")
    if status in Job.Status.values:
        jobs = jobs.filter(status=status)
    q = request.GET.get("q", "").strip()
    if q:
        jobs = jobs.filter(Q(title__icontains=q) | Q(location__icontains=q))
    page = Paginator(jobs, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "recruiter/jobs.html", {
        "page_obj": page, "status": status, "q": q, "statuses": Job.Status.choices,
    })




@recruiter_required
@require_POST
def category_create(request):
    name = request.POST.get("name", "").strip()

    if not name:
        return JsonResponse(
            {"success": False, "error": "Category name is required."},
            status=400,
        )

    if len(name) > 100:
        return JsonResponse(
            {"success": False, "error": "Category name cannot exceed 100 characters."},
            status=400,
        )

    existing = JobCategory.objects.filter(name__iexact=name).first()

    if existing:
        return JsonResponse(
            {
                "success": True,
                "id": existing.pk,
                "name": existing.name,
                "existing": True,
            }
        )

    category = JobCategory(name=name)
    try:
        category.save()
    except IntegrityError:
        existing = JobCategory.objects.filter(name__iexact=name).first()
        if existing:
            return JsonResponse(
                {
                    "success": True,
                    "id": existing.pk,
                    "name": existing.name,
                    "existing": True,
                }
            )
        return JsonResponse(
            {"success": False, "error": "A category with this name already exists."},
            status=400,
        )

    return JsonResponse(
        {
            "success": True,
            "id": category.pk,
            "name": category.name,
            "existing": False,
        },
        status=201,
    )







@recruiter_required
def job_create(request):
    profile = request.user.recruiter_profile
    form = JobForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        job = form.save(commit=False)
        job.company = profile.company
        job.created_by = request.user
        job.status = Job.Status.DRAFT
        job.save()
        if request.POST.get("action") == "publish":
            try:
                job.transition_to(Job.Status.PUBLISHED)
                messages.success(request, f"“{job.title}” has been published.")
            except ValidationError as exc:
                messages.warning(request, f"Saved as draft. {exc.messages[0]}")
        else:
            messages.success(request, f"“{job.title}” was saved as a draft.")
        return redirect("jobs:recruiter_list")
    return render(request, "recruiter/job_form.html", {"form": form, "job": None})


@recruiter_required
def job_edit(request, pk):
    job = _own_job_or_404(request, pk)
    form = JobForm(request.POST or None, instance=job)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Job updated.")
        return redirect("jobs:recruiter_list")
    return render(request, "recruiter/job_form.html", {"form": form, "job": job})


@recruiter_required
@require_POST
def job_publish(request, pk):
    job = _own_job_or_404(request, pk)
    try:
        job.transition_to(Job.Status.PUBLISHED)
        messages.success(request, f"“{job.title}” is now published.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("jobs:recruiter_list")


@recruiter_required
@require_POST
def job_close(request, pk):
    job = _own_job_or_404(request, pk)
    try:
        job.transition_to(Job.Status.CLOSED)
        messages.success(request, f"“{job.title}” has been closed.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("jobs:recruiter_list")


@recruiter_required
def job_delete(request, pk):
    job = _own_job_or_404(request, pk)
    if request.method == "POST":
        try:
            title = job.title
            job.delete()
            messages.success(request, f"“{title}” was deleted.")
        except ProtectedError:
            messages.error(
                request,
                "This job has applications, so it cannot be deleted. Close it instead to "
                "keep the recruitment history.",
            )
        return redirect("jobs:recruiter_list")
    return render(request, "includes/confirm_delete.html", {
        "object_label": f"the job “{job.title}”",
        "cancel_url": "jobs:recruiter_list",
        "warning": "Jobs that already received applications cannot be deleted; close them instead.",
    })
