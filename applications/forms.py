from django import forms

from accounts.forms import StyledFormMixin
from candidates.models import CandidateResume
from core.validators import validate_resume

from .models import JobApplication


class ApplicationForm(StyledFormMixin, forms.Form):
    cover_letter = forms.CharField(
        min_length=30,
        widget=forms.Textarea(attrs={"rows": 8}),
        help_text="Tell the recruiter why you are a good fit (at least 30 characters).",
    )
    selected_resume = forms.ModelChoiceField(
        queryset=CandidateResume.objects.none(),
        required=False,
        label="Select a saved resume",
        empty_label=None,
    )
    upload_new_resume = forms.FileField(
        required=False,
        validators=[validate_resume],
        label="Or upload a new resume",
        help_text="Optional. PDF, DOC or DOCX, max 5 MB.",
    )
    save_to_profile = forms.BooleanField(
        required=False,
        initial=True,
        label="Save this uploaded resume to my saved resumes collection",
    )
    make_default = forms.BooleanField(
        required=False,
        initial=False,
        label="Set this uploaded resume as my default resume",
    )
    # Legacy resume field preserved for form compatibility if supplied
    resume = forms.FileField(
        required=False,
        validators=[validate_resume],
    )

    def __init__(self, *args, candidate=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.candidate = candidate
        if candidate:
            user_resumes = candidate.resumes.all().order_by("-is_default", "-created_at")
            self.fields["selected_resume"].queryset = user_resumes
            default_res = candidate.get_default_resume()
            if default_res:
                self.fields["selected_resume"].initial = default_res.pk
            if not user_resumes.exists():
                self.fields["selected_resume"].widget = forms.HiddenInput()
                self.fields["selected_resume"].required = False
        else:
            self.fields["selected_resume"].widget = forms.HiddenInput()
        self._style_fields()

    def clean(self):
        cleaned = super().clean()
        has_new_upload = bool(cleaned.get("upload_new_resume") or cleaned.get("resume"))
        selected_res = cleaned.get("selected_resume")

        # Security check: verify selected resume belongs to this candidate
        if selected_res and self.candidate and selected_res.candidate_id != self.candidate.pk:
            self.add_error("selected_resume", "You cannot select another candidate's resume.")

        has_existing = bool(selected_res or (self.candidate and self.candidate.resume))

        if not has_new_upload and not has_existing:
            self.add_error("upload_new_resume", "Please upload a resume or select one from your saved resumes.")
        return cleaned


class StatusUpdateForm(StyledFormMixin, forms.Form):
    """Recruiter-only. Choices are limited to legal transitions from the
    application's *current* status; the service layer re-checks them."""

    new_status = forms.ChoiceField(choices=[], label="Move to")
    note = forms.CharField(
        required=False, max_length=1000, label="Note (optional)",
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, application, **kwargs):
        super().__init__(*args, **kwargs)
        order = [s for s, _ in JobApplication.Status.choices]
        allowed = sorted(application.allowed_next_statuses(), key=order.index)
        self.fields["new_status"].choices = [(s, JobApplication.Status(s).label) for s in allowed]
        self._style_fields()
