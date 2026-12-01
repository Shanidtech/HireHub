import mimetypes

from django.contrib import messages
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import recruiter_required

from .forms import CompanyForm, RecruiterProfileForm
from .models import Company


@recruiter_required
def profile(request):
    """Edit the recruiter's own company and personal recruiter profile."""
    recruiter = request.user.recruiter_profile
    company = recruiter.company
    company_form = CompanyForm(
        request.POST or None, request.FILES or None, instance=company, prefix="company"
    )
    recruiter_form = RecruiterProfileForm(request.POST or None, instance=recruiter, prefix="me")
    if request.method == "POST" and company_form.is_valid() and recruiter_form.is_valid():
        old_logo = Company.objects.get(pk=company.pk).logo.name
        with transaction.atomic():
            company_form.save()
            recruiter_form.save()
        if old_logo and old_logo != company.logo.name:
            company.logo.storage.delete(old_logo)
        messages.success(request, "Company profile updated.")
        return redirect("companies:profile")
    return render(request, "recruiter/company_profile.html", {
        "company_form": company_form, "recruiter_form": recruiter_form, "company": company,
    })


def company_logo(request, pk):
    """Public logo endpoint. Only the logo field is ever served here, and only
    PNG/JPEG content (validated on upload)."""
    company = get_object_or_404(Company, pk=pk)
    if not company.logo:
        raise Http404("No logo")
    try:
        handle = company.logo.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("No logo")
    content_type = mimetypes.guess_type(company.logo.name)[0] or "image/png"
    response = FileResponse(handle, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "public, max-age=3600"
    return response
