from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import candidate_required, recruiter_required
from applications.models import JobApplication

from .forms import InterviewForm
from .models import Interview

SCHEDULABLE_STATUSES = (JobApplication.Status.REVIEWING, JobApplication.Status.SHORTLISTED)


def _company_interviews(request):
    return Interview.objects.filter(
        application__job__company=request.user.recruiter_profile.company
    ).select_related("application", "application__candidate", "application__job")


def _company_application_or_404(request, pk):
    return get_object_or_404(
        JobApplication.objects.select_related("candidate", "job"),
        pk=pk, job__company=request.user.recruiter_profile.company,
    )


@recruiter_required
def recruiter_list(request):
    interviews = _company_interviews(request)
    status = request.GET.get("status", "")
    if status in Interview.Status.values:
        interviews = interviews.filter(status=status)
    page = Paginator(interviews.order_by("-scheduled_at"), 15).get_page(request.GET.get("page"))
    return render(request, "recruiter/interviews.html", {
        "page_obj": page, "status": status, "statuses": Interview.Status.choices,
        "now": timezone.now(),
    })


@recruiter_required
def schedule(request, application_pk):
    application = _company_application_or_404(request, application_pk)
    if application.status not in SCHEDULABLE_STATUSES:
        messages.error(
            request, "Interviews can only be scheduled for applications that are Reviewing or Shortlisted."
        )
        return redirect("applications:recruiter_detail", pk=application.pk)
    form = InterviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        interview = form.save(commit=False)
        interview.application = application
        interview.scheduled_by = request.user
        interview.status = Interview.Status.SCHEDULED
        interview.save()
        messages.success(request, "Interview scheduled.")
        return redirect("applications:recruiter_detail", pk=application.pk)
    return render(request, "recruiter/interview_form.html", {
        "form": form, "application": application, "interview": None,
    })


@recruiter_required
def edit(request, pk):
    interview = get_object_or_404(_company_interviews(request), pk=pk)
    if not interview.is_active:
        messages.error(request, "Completed or cancelled interviews can't be edited.")
        return redirect("interviews:recruiter_list")
    previous_time = interview.scheduled_at
    form = InterviewForm(request.POST or None, instance=interview)
    if request.method == "POST" and form.is_valid():
        updated = form.save(commit=False)
        if updated.scheduled_at != previous_time:
            updated.previous_scheduled_at = previous_time
            updated.reschedule_count += 1
            updated.status = Interview.Status.RESCHEDULED
            messages.success(request, "Interview rescheduled.")
        else:
            messages.success(request, "Interview updated.")
        updated.save()
        return redirect("interviews:recruiter_list")
    return render(request, "recruiter/interview_form.html", {
        "form": form, "application": interview.application, "interview": interview,
    })


@recruiter_required
@require_POST
def cancel(request, pk):
    interview = get_object_or_404(_company_interviews(request), pk=pk)
    if interview.is_active:
        interview.status = Interview.Status.CANCELLED
        interview.save(update_fields=["status", "updated_at"])
        messages.success(request, "Interview cancelled.")
    else:
        messages.error(request, "Only scheduled interviews can be cancelled.")
    return redirect("interviews:recruiter_list")


@recruiter_required
@require_POST
def complete(request, pk):
    interview = get_object_or_404(_company_interviews(request), pk=pk)
    if interview.is_active:
        interview.status = Interview.Status.COMPLETED
        interview.save(update_fields=["status", "updated_at"])
        messages.success(request, "Interview marked as completed.")
    else:
        messages.error(request, "Only scheduled interviews can be completed.")
    return redirect("interviews:recruiter_list")


@candidate_required
def candidate_list(request):
    """A candidate sees only interviews attached to their own applications."""
    interviews = Interview.objects.filter(
        application__candidate=request.user.candidate_profile
    ).select_related("application", "application__job", "application__job__company")
    return render(request, "candidate/interviews.html", {
        "interviews": interviews.order_by("scheduled_at"), "now": timezone.now(),
    })
