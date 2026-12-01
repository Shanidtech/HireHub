from datetime import timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.forms import StyledFormMixin

from .models import Job, JobCategory

SORT_CHOICES = [
    ("newest", "Newest first"),
    ("oldest", "Oldest first"),
    ("title", "Job title (A–Z)"),
    ("salary_high", "Salary: high to low"),
    ("salary_low", "Salary: low to high"),
]

POSTED_CHOICES = [
    ("", "Any time"),
    ("1", "Last 24 hours"),
    ("7", "Last 7 days"),
    ("30", "Last 30 days"),
]


class JobFilterForm(StyledFormMixin, forms.Form):
    """GET form for the public listing. All values are validated choices or
    plain text; ordering is mapped from a whitelist, never taken from input."""

    q = forms.CharField(required=False, max_length=100, label="Keywords")
    location = forms.CharField(required=False, max_length=100)
    job_type = forms.ChoiceField(required=False, choices=[("", "All types")] + Job.JobType.choices)
    work_mode = forms.ChoiceField(required=False, choices=[("", "All modes")] + Job.WorkMode.choices)
    category = forms.ModelChoiceField(
        required=False, queryset=JobCategory.objects.all(), to_field_name="slug", empty_label="All categories"
    )
    education = forms.ChoiceField(required=False, choices=[("", "Any education")] + Job.Education.choices)
    min_salary = forms.DecimalField(required=False, min_value=0, max_digits=12, decimal_places=2, label="Min salary")
    max_salary = forms.DecimalField(required=False, min_value=0, max_digits=12, decimal_places=2, label="Max salary")
    posted = forms.ChoiceField(required=False, choices=POSTED_CHOICES, label="Date posted")
    sort = forms.ChoiceField(required=False, choices=SORT_CHOICES)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields["q"].widget.attrs["placeholder"] = "Job title, skill or company"
        self.fields["location"].widget.attrs["placeholder"] = "City or region"

    def clean(self):
        cleaned = super().clean()
        lo, hi = cleaned.get("min_salary"), cleaned.get("max_salary")
        if lo is not None and hi is not None and lo > hi:
            self.add_error("max_salary", "Max salary must be at least the min salary.")
        return cleaned

    def has_active_filters(self):
        data = getattr(self, "cleaned_data", {})
        return any(v not in (None, "") for k, v in data.items() if k != "sort")

    def apply(self, queryset):
        """Return the filtered + sorted queryset. Invalid fields are ignored."""
        from django.db.models import F, Q
        from django.db.models.functions import Coalesce

        data = getattr(self, "cleaned_data", {})
        queryset = queryset.annotate(
            sal_min=Coalesce("minimum_salary", "maximum_salary"),
            sal_max=Coalesce("maximum_salary", "minimum_salary"),
        )

        for term in (data.get("q") or "").split():
            queryset = queryset.filter(
                Q(title__icontains=term)
                | Q(company__name__icontains=term)
                | Q(description__icontains=term)
                | Q(required_skills__icontains=term)
            )
        if data.get("location"):
            queryset = queryset.filter(location__icontains=data["location"].strip())
        if data.get("job_type"):
            queryset = queryset.filter(job_type=data["job_type"])
        if data.get("work_mode"):
            queryset = queryset.filter(work_mode=data["work_mode"])
        if data.get("category"):
            queryset = queryset.filter(category=data["category"])
        if data.get("education"):
            queryset = queryset.filter(education_requirement=data["education"])

        # Salary: the job's range must overlap the requested range. A job with
        # only one bound uses it for both ends; jobs with no salary are
        # excluded whenever a salary filter is active.
        if data.get("min_salary") is not None:
            queryset = queryset.filter(sal_max__gte=data["min_salary"])
        if data.get("max_salary") is not None:
            queryset = queryset.filter(sal_min__lte=data["max_salary"])

        if data.get("posted"):
            since = timezone.now() - timedelta(days=int(data["posted"]))
            queryset = queryset.filter(published_at__gte=since)

        ordering = {
            "newest": ("-published_at", "-id"),
            "oldest": ("published_at", "id"),
            "title": ("title", "id"),
            "salary_high": (F("sal_max").desc(nulls_last=True), "-id"),
            "salary_low": (F("sal_min").asc(nulls_last=True), "-id"),
        }[data.get("sort") or "newest"]
        return queryset.order_by(*ordering)


class JobForm(StyledFormMixin, forms.ModelForm):
    """Recruiter/admin job editor. Company, creator and status are never
    form fields, so they cannot be tampered with through the POST body."""

    class Meta:
        model = Job
        fields = [
            "title", "category", "description", "location", "job_type", "work_mode",
            "minimum_salary", "maximum_salary", "experience_level", "required_skills",
            "education_requirement", "application_deadline", "vacancies",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 8}),
            "required_skills": forms.Textarea(attrs={"rows": 2}),
            "application_deadline": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields["minimum_salary"].widget.attrs["min"] = 0
        self.fields["maximum_salary"].widget.attrs["min"] = 0
        self.fields["vacancies"].widget.attrs["min"] = 1

    def clean_application_deadline(self):
        deadline = self.cleaned_data.get("application_deadline")
        if deadline and deadline < timezone.localdate():
            # Allow an unchanged historical deadline on an existing job.
            if not (self.instance.pk and self.instance.application_deadline == deadline):
                raise ValidationError("The application deadline cannot be in the past.")
        return deadline

    def clean(self):
        cleaned = super().clean()
        lo, hi = cleaned.get("minimum_salary"), cleaned.get("maximum_salary")
        if lo is not None and hi is not None and lo > hi:
            self.add_error("maximum_salary", "Maximum salary cannot be lower than minimum salary.")
        return cleaned
