"""Custom administrator dashboard (staff only).

Deletion policy: anything that owns recruitment history is PROTECTED. Those
records can be deactivated or closed, never silently cascaded away.
"""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import admin_required
from applications.models import ApplicationStatusHistory, JobApplication
from candidates.models import CandidateProfile
from companies.forms import CompanyForm
from companies.models import Company, RecruiterProfile
from interviews.models import Interview
from jobs.forms import JobForm
from jobs.models import Job, JobCategory

from .forms import CategoryForm
from .views import _status_counts

User = get_user_model()
PAGE = 20


def _page(request, queryset, size=PAGE):
    return Paginator(queryset, size).get_page(request.GET.get("page"))


@admin_required
def overview(request):
    open_jobs = Job.objects.open()
    breakdown = _status_counts(JobApplication.objects.all())
    total_apps = sum(i["count"] for i in breakdown)
    for item in breakdown:
        item["percent"] = round(item["count"] * 100 / total_apps) if total_apps else 0
    stats = {
        "candidates": CandidateProfile.objects.count(),
        "recruiters": RecruiterProfile.objects.count(),
        "companies": Company.objects.count(),
        "jobs": Job.objects.count(),
        "published_jobs": Job.objects.filter(status=Job.Status.PUBLISHED).count(),
        "open_jobs": open_jobs.count(),
        "applications": total_apps,
        "upcoming_interviews": Interview.objects.filter(
            status__in=Interview.ACTIVE_STATUSES, scheduled_at__gte=timezone.now()
        ).count(),
    }
    return render(request, "admin_dashboard/dashboard.html", {
        "stats": stats, "breakdown": breakdown,
        "recent_applications": JobApplication.objects.select_related("candidate", "job", "job__company")[:6],
        "recent_history": ApplicationStatusHistory.objects.select_related(
            "application__candidate", "application__job", "changed_by").order_by("-changed_at")[:6],
    })


# ------------------------------------------------------------------ candidates
@admin_required
def candidates(request):
    qs = (
        CandidateProfile.objects.select_related("user")
        .annotate(app_count=Count("applications"))
        .order_by("full_name", "id")
    )
    q = request.GET.get("q", "").strip()
    state = request.GET.get("state", "")
    if q:
        qs = qs.filter(Q(full_name__icontains=q) | Q(user__username__icontains=q)
                       | Q(user__email__icontains=q) | Q(skills__icontains=q))
    if state == "active":
        qs = qs.filter(user__is_active=True)
    elif state == "inactive":
        qs = qs.filter(user__is_active=False)
    return render(request, "admin_dashboard/candidates.html", {
        "page_obj": _page(request, qs), "q": q, "state": state,
    })


@admin_required
def candidate_detail(request, pk):
    candidate = get_object_or_404(CandidateProfile.objects.select_related("user"), pk=pk)
    return render(request, "admin_dashboard/candidate_detail.html", {
        "candidate": candidate,
        "applications": candidate.applications.select_related("job", "job__company"),
    })


def _toggle_user(request, user, label):
    if user.pk == request.user.pk:
        messages.error(request, "You cannot deactivate your own account.")
    elif user.is_staff or user.is_superuser:
        messages.error(request, "Staff accounts are managed in the Django admin.")
    else:
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        messages.success(request, f"{label} {'activated' if user.is_active else 'deactivated'}.")


@admin_required
@require_POST
def candidate_toggle_active(request, pk):
    candidate = get_object_or_404(CandidateProfile.objects.select_related("user"), pk=pk)
    _toggle_user(request, candidate.user, candidate.full_name)
    if request.POST.get("next_page") == "detail":
        return redirect("dashboard:admin_candidate_detail", pk=pk)
    return redirect("dashboard:admin_candidates")


# ------------------------------------------------------ companies & recruiters
@admin_required
def companies(request):
    qs = Company.objects.annotate(
        job_count=Count("jobs", distinct=True), recruiter_count=Count("recruiters", distinct=True)
    ).order_by("name", "id")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(location__icontains=q))
    return render(request, "admin_dashboard/companies.html", {"page_obj": _page(request, qs), "q": q})


@admin_required
def company_edit(request, pk):
    company = get_object_or_404(Company, pk=pk)
    form = CompanyForm(request.POST or None, request.FILES or None, instance=company)
    if request.method == "POST" and form.is_valid():
        old_logo = Company.objects.get(pk=company.pk).logo.name
        form.save()
        if old_logo and old_logo != company.logo.name:
            company.logo.storage.delete(old_logo)
        messages.success(request, "Company updated.")
        return redirect("dashboard:admin_companies")
    return render(request, "admin_dashboard/form.html", {
        "form": form, "title": f"Edit company: {company.name}", "cancel_url": "dashboard:admin_companies",
        "multipart": True,
    })


@admin_required
def company_delete(request, pk):
    company = get_object_or_404(Company, pk=pk)
    if request.method == "POST":
        try:
            name = company.name
            company.delete()
            messages.success(request, f"Company “{name}” deleted.")
        except ProtectedError:
            messages.error(
                request,
                "This company still has recruiters or jobs and cannot be deleted. "
                "Close its jobs and deactivate its recruiters instead.",
            )
        return redirect("dashboard:admin_companies")
    return render(request, "includes/confirm_delete.html", {
        "object_label": f"the company “{company.name}”",
        "cancel_url": "dashboard:admin_companies",
        "warning": "Companies with recruiters or jobs are protected and cannot be deleted.",
    })


@admin_required
def recruiters(request):
    qs = RecruiterProfile.objects.select_related("user", "company")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(full_name__icontains=q) | Q(company__name__icontains=q)
                       | Q(user__username__icontains=q) | Q(user__email__icontains=q))
    return render(request, "admin_dashboard/recruiters.html", {"page_obj": _page(request, qs), "q": q})


@admin_required
@require_POST
def recruiter_toggle_active(request, pk):
    recruiter = get_object_or_404(RecruiterProfile.objects.select_related("user"), pk=pk)
    _toggle_user(request, recruiter.user, recruiter.full_name)
    return redirect("dashboard:admin_recruiters")


# ------------------------------------------------------------------------ jobs
@admin_required
def jobs(request):
    qs = (
        Job.objects.select_related("company", "category")
        .annotate(app_count=Count("applications"))
        .order_by("-created_at", "-id")
    )
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    category = request.GET.get("category", "")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(company__name__icontains=q) | Q(location__icontains=q))
    if status in Job.Status.values:
        qs = qs.filter(status=status)
    if category.isdigit():
        qs = qs.filter(category_id=int(category))
    return render(request, "admin_dashboard/jobs.html", {
        "page_obj": _page(request, qs), "q": q, "status": status, "category": category,
        "statuses": Job.Status.choices, "categories": JobCategory.objects.all(),
    })


@admin_required
def job_edit(request, pk):
    job = get_object_or_404(Job, pk=pk)
    form = JobForm(request.POST or None, instance=job)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Job updated.")
        return redirect("dashboard:admin_jobs")
    return render(request, "admin_dashboard/form.html", {
        "form": form, "title": f"Edit job: {job.title}", "cancel_url": "dashboard:admin_jobs",
    })


@admin_required
@require_POST
def job_status(request, pk, action):
    job = get_object_or_404(Job, pk=pk)
    target = {"publish": Job.Status.PUBLISHED, "close": Job.Status.CLOSED}.get(action)
    if target is None:
        messages.error(request, "Unknown action.")
    else:
        try:
            job.transition_to(target)
            messages.success(request, f"“{job.title}” is now {job.get_status_display().lower()}.")
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
    return redirect("dashboard:admin_jobs")


@admin_required
def job_delete(request, pk):
    job = get_object_or_404(Job, pk=pk)
    if request.method == "POST":
        try:
            title = job.title
            job.delete()
            messages.success(request, f"Job “{title}” deleted.")
        except ProtectedError:
            messages.error(request, "This job has applications and cannot be deleted. Close it instead.")
        return redirect("dashboard:admin_jobs")
    return render(request, "includes/confirm_delete.html", {
        "object_label": f"the job “{job.title}”",
        "cancel_url": "dashboard:admin_jobs",
        "warning": "Jobs with applications are protected and cannot be deleted.",
    })


# ------------------------------------------------------------------ categories
@admin_required
def categories(request):
    qs = JobCategory.objects.annotate(job_count=Count("jobs")).order_by("name", "id")
    return render(request, "admin_dashboard/categories.html", {"page_obj": _page(request, qs)})


@admin_required
def category_create(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category created.")
        return redirect("dashboard:admin_categories")
    return render(request, "admin_dashboard/form.html", {
        "form": form, "title": "New category", "cancel_url": "dashboard:admin_categories",
    })


@admin_required
def category_edit(request, pk):
    category = get_object_or_404(JobCategory, pk=pk)
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category updated.")
        return redirect("dashboard:admin_categories")
    return render(request, "admin_dashboard/form.html", {
        "form": form, "title": f"Edit category: {category.name}", "cancel_url": "dashboard:admin_categories",
    })


@admin_required
def category_delete(request, pk):
    category = get_object_or_404(JobCategory, pk=pk)
    if request.method == "POST":
        try:
            name = category.name
            category.delete()
            messages.success(request, f"Category “{name}” deleted.")
        except ProtectedError:
            messages.error(request, "This category is used by jobs and cannot be deleted.")
        return redirect("dashboard:admin_categories")
    return render(request, "includes/confirm_delete.html", {
        "object_label": f"the category “{category.name}”",
        "cancel_url": "dashboard:admin_categories",
        "warning": "Categories that are used by jobs are protected.",
    })


# ----------------------------------------------- applications, interviews, history
@admin_required
def applications(request):
    qs = JobApplication.objects.select_related("candidate", "job", "job__company")
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    if q:
        qs = qs.filter(Q(candidate__full_name__icontains=q) | Q(job__title__icontains=q)
                       | Q(job__company__name__icontains=q))
    if status in JobApplication.Status.values:
        qs = qs.filter(status=status)
    return render(request, "admin_dashboard/applications.html", {
        "page_obj": _page(request, qs), "q": q, "status": status,
        "statuses": JobApplication.Status.choices,
    })


@admin_required
def application_detail(request, pk):
    application = get_object_or_404(
        JobApplication.objects.select_related("candidate", "candidate__user", "job", "job__company"), pk=pk
    )
    return render(request, "admin_dashboard/application_detail.html", {
        "application": application,
        "history": application.status_history.select_related("changed_by"),
        "interviews": application.interviews.all(),
    })


@admin_required
def interviews(request):
    qs = Interview.objects.select_related(
        "application", "application__candidate", "application__job", "application__job__company", "scheduled_by"
    ).order_by("-scheduled_at")
    status = request.GET.get("status", "")
    q = request.GET.get("q", "").strip()
    if status in Interview.Status.values:
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(Q(application__candidate__full_name__icontains=q)
                       | Q(application__job__title__icontains=q)
                       | Q(application__job__company__name__icontains=q))
    return render(request, "admin_dashboard/interviews.html", {
        "page_obj": _page(request, qs), "status": status, "q": q,
        "statuses": Interview.Status.choices,
    })


@admin_required
def history(request):
    """Read-only audit trail: there is deliberately no edit or delete here."""
    qs = ApplicationStatusHistory.objects.select_related(
        "application", "application__candidate", "application__job", "changed_by"
    ).order_by("-changed_at", "-id")
    status = request.GET.get("status", "")
    q = request.GET.get("q", "").strip()
    if status in JobApplication.Status.values:
        qs = qs.filter(new_status=status)
    if q:
        qs = qs.filter(Q(application__candidate__full_name__icontains=q)
                       | Q(application__job__title__icontains=q)
                       | Q(changed_by__username__icontains=q))
    return render(request, "admin_dashboard/status_history.html", {
        "page_obj": _page(request, qs), "status": status, "q": q,
        "statuses": JobApplication.Status.choices,
    })
