import os

from django import forms

from accounts.forms import StyledFormMixin
from core.validators import validate_profile_picture, validate_resume

from .models import CandidateProfile, CandidateResume


class CandidateProfileForm(StyledFormMixin, forms.ModelForm):
    profile_picture = forms.ImageField(
        required=False,
        validators=[validate_profile_picture],
        label="Profile picture",
        help_text="Optional. PNG or JPG, max 2 MB.",
    )

    class Meta:
        model = CandidateProfile
        fields = [
            "full_name",
            "phone",
            "location",
            "skills",
            "education",
            "experience_years",
            "profile_picture",
            "linkedin_url",
            "github_url",
            "portfolio_url",
        ]
        widgets = {
            "skills": forms.Textarea(attrs={"rows": 3}),
            "linkedin_url": forms.URLInput(attrs={"placeholder": "https://linkedin.com/in/username"}),
            "github_url": forms.URLInput(attrs={"placeholder": "https://github.com/username"}),
            "portfolio_url": forms.URLInput(attrs={"placeholder": "https://yourportfolio.com"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()


class ResumeUploadForm(StyledFormMixin, forms.ModelForm):
    display_name = forms.CharField(
        max_length=150,
        required=False,
        label="Display name",
        help_text="Optional friendly label, e.g. Python Developer Resume. Defaults to filename.",
    )
    make_default = forms.BooleanField(
        required=False,
        label="Set as default resume",
        help_text="Check to automatically select this resume when applying for jobs.",
    )

    class Meta:
        model = CandidateResume
        fields = ["file", "display_name"]
        labels = {"file": "Resume file"}
        help_texts = {"file": "PDF, DOC or DOCX. Maximum 5 MB."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields["file"].validators = [validate_resume]

    def clean_display_name(self):
        name = self.cleaned_data.get("display_name", "").strip()
        if not name:
            upload = self.cleaned_data.get("file")
            if upload and hasattr(upload, "name"):
                base, _ = os.path.splitext(upload.name)
                name = base.replace("_", " ").replace("-", " ").title()[:150]
            else:
                name = "My Resume"
        return name


class ResumeRenameForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = CandidateResume
        fields = ["display_name"]
        labels = {"display_name": "Resume display name"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()


# Legacy form kept for backwards compatibility with any existing reference
class ResumeForm(StyledFormMixin, forms.ModelForm):
    resume = forms.FileField(
        label="Resume file", help_text="PDF, DOC or DOCX. Maximum 5 MB.",
    )

    class Meta:
        model = CandidateProfile
        fields = ["resume"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields["resume"].validators = [validate_resume]

