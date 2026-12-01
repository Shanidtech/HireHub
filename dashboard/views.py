"""Role dashboards. Every statistic is a real ORM aggregate, scoped to the
current user's permitted records."""
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.permissions import (
    candidate_required, recruiter_required, redirect_for_role,
)
from applications.models import JobApplication
from interviews.models import Interview
from jobs.models import Job


def home(request):
    """Send the visitor to the dashboard that matches their role."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    return redirect_for_role(request.user)


def _status_counts(queryset):
    counts = dict(queryset.values_list("status").annotate(n=Count("id")))
    return [
        {"value": value, "label": label, "count": counts.get(value, 0)}
        for value, label in JobApplication.Status.choices
    ]


@candidate_required
def candidate_dashboard(request):
    candidate = request.user.candidate_profile
    applications = candidate.applications.all()
    upcoming = Interview.objects.filter(
        application__candidate=candidate,
        status__in=Interview.ACTIVE_STATUSES,
        scheduled_at__gte=timezone.now(),
    ).select_related("application__job", "application__job__company").order_by("scheduled_at")
    stats = {
        "total": applications.count(),
        "reviewing": applications.filter(status=JobApplication.Status.REVIEWING).count(),
        "shortlisted": applications.filter(status=JobApplication.Status.SHORTLISTED).count(),
        "upcoming_interviews": upcoming.count(),
    }
    return render(request, "candidate/dashboard.html", {
        "candidate": candidate,
        "stats": stats,
        "recent_applications": applications.select_related("job", "job__company")[:5],
        "upcoming_interviews": upcoming[:5],
        "saved_count": candidate.saved_jobs.count(),
    })


def _recruiter_scope(request):
    company = request.user.recruiter_profile.company
    jobs = Job.objects.filter(company=company)
    applications = JobApplication.objects.filter(job__company=company)
    interviews = Interview.objects.filter(application__job__company=company)
    return company, jobs, applications, interviews


@recruiter_required
def recruiter_dashboard(request):
    company, jobs, applications, interviews = _recruiter_scope(request)
    upcoming = interviews.filter(
        status__in=Interview.ACTIVE_STATUSES, scheduled_at__gte=timezone.now()
    ).select_related("application__candidate", "application__job").order_by("scheduled_at")
    stats = {
        "total_jobs": jobs.count(),
        "published_jobs": jobs.filter(status=Job.Status.PUBLISHED).count(),
        "closed_jobs": jobs.filter(status=Job.Status.CLOSED).count(),
        "total_applications": applications.count(),
        "awaiting_review": applications.filter(status=JobApplication.Status.SUBMITTED).count(),
        "shortlisted": applications.filter(status=JobApplication.Status.SHORTLISTED).count(),
        "upcoming_interviews": upcoming.count(),
    }
    return render(request, "recruiter/dashboard.html", {
        "company": company,
        "stats": stats,
        "recent_applications": applications.select_related("candidate", "job")[:6],
        "upcoming_interviews": upcoming[:5],
    })


@recruiter_required
def recruiter_statistics(request):
    company, jobs, applications, _ = _recruiter_scope(request)
    per_job = jobs.annotate(
        total=Count("applications", distinct=True),
        submitted=Count("applications", filter=Q(applications__status="submitted"), distinct=True),
        reviewing=Count("applications", filter=Q(applications__status="reviewing"), distinct=True),
        shortlisted=Count("applications", filter=Q(applications__status="shortlisted"), distinct=True),
        accepted=Count("applications", filter=Q(applications__status="accepted"), distinct=True),
        rejected=Count("applications", filter=Q(applications__status="rejected"), distinct=True),
    ).order_by("-total", "title")
    breakdown = _status_counts(applications)
    total = sum(item["count"] for item in breakdown)
    for item in breakdown:
        item["percent"] = round(item["count"] * 100 / total) if total else 0
    return render(request, "recruiter/statistics.html", {
        "company": company, "per_job": per_job, "breakdown": breakdown, "total": total,
    })
