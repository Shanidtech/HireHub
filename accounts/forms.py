import os

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from candidates.models import CandidateProfile, CandidateResume, phone_validator
from companies.models import Company, RecruiterProfile
from core.validators import (
    validate_external_url,
    validate_logo,
    validate_profile_picture,
    validate_resume,
)

User = get_user_model()


class StyledFormMixin:
    """Apply Bootstrap classes to widgets so templates stay simple."""

    def _style_fields(self):
        for field in self.fields.values():
            widget = field.widget
            css = widget.attrs.get("class", "")
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = f"{css} form-check-input".strip()
            elif isinstance(widget, forms.Select):
                widget.attrs["class"] = f"{css} form-select".strip()
            elif not isinstance(widget, forms.FileInput):
                widget.attrs["class"] = f"{css} form-control".strip()
            else:
                widget.attrs["class"] = f"{css} form-control".strip()


class LoginForm(StyledFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({"autofocus": True, "autocomplete": "username"})
        self.fields["password"].widget.attrs.update({"autocomplete": "current-password"})
        self._style_fields()


class BaseRegistrationForm(StyledFormMixin, forms.Form):
    full_name = forms.CharField(max_length=150)
    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two password fields do not match.")
        elif p1:
            candidate_user = User(username=cleaned.get("username", ""), email=cleaned.get("email", ""))
            try:
                validate_password(p1, candidate_user)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def _create_user(self):
        first, _, last = self.cleaned_data["full_name"].strip().partition(" ")
        return User.objects.create_user(
            username=self.cleaned_data["username"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password1"],
            first_name=first[:150],
            last_name=last[:150],
        )


class CandidateRegistrationForm(BaseRegistrationForm):
    field_order = [
        "full_name", "username", "email", "password1", "password2",
        "phone", "location", "skills", "education", "experience_years",
        "profile_picture", "linkedin_url", "github_url", "portfolio_url", "resume",
    ]
    phone = forms.CharField(max_length=20, validators=[phone_validator])
    location = forms.CharField(max_length=120)
    skills = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}), help_text="Comma-separated, e.g. Python, SQL, Django"
    )
    education = forms.CharField(max_length=200, help_text="Highest qualification, e.g. B.Tech Computer Science")
    experience_years = forms.IntegerField(min_value=0, max_value=60, label="Years of experience")
    profile_picture = forms.ImageField(
        required=False,
        validators=[validate_profile_picture],
        label="Profile picture",
        help_text="Optional. PNG or JPG, max 2 MB.",
    )
    linkedin_url = forms.URLField(
        required=False,
        validators=[validate_external_url],
        label="LinkedIn profile",
        widget=forms.URLInput(attrs={"placeholder": "https://linkedin.com/in/username"}),
        help_text="Optional.",
    )
    github_url = forms.URLField(
        required=False,
        validators=[validate_external_url],
        label="GitHub profile",
        widget=forms.URLInput(attrs={"placeholder": "https://github.com/username"}),
        help_text="Optional.",
    )
    portfolio_url = forms.URLField(
        required=False,
        validators=[validate_external_url],
        label="Portfolio website",
        widget=forms.URLInput(attrs={"placeholder": "https://yourportfolio.com"}),
        help_text="Optional.",
    )
    resume = forms.FileField(
        required=False, validators=[validate_resume], help_text="Optional. PDF, DOC or DOCX, max 5 MB."
    )

    @transaction.atomic
    def save(self):
        """User, candidate profile, and initial resume are created together."""
        user = self._create_user()
        candidate = CandidateProfile.objects.create(
            user=user,
            full_name=self.cleaned_data["full_name"].strip(),
            phone=self.cleaned_data["phone"],
            location=self.cleaned_data["location"].strip(),
            skills=self.cleaned_data["skills"].strip(),
            education=self.cleaned_data["education"].strip(),
            experience_years=self.cleaned_data["experience_years"],
            profile_picture=self.cleaned_data.get("profile_picture") or "",
            linkedin_url=self.cleaned_data.get("linkedin_url", "").strip(),
            github_url=self.cleaned_data.get("github_url", "").strip(),
            portfolio_url=self.cleaned_data.get("portfolio_url", "").strip(),
            resume=self.cleaned_data.get("resume") or "",
        )
        resume_file = self.cleaned_data.get("resume")
        if resume_file:
            base, _ = os.path.splitext(resume_file.name)
            name = base.replace("_", " ").replace("-", " ").title()[:150] or "Initial Resume"
            CandidateResume.objects.create(
                candidate=candidate,
                file=resume_file,
                display_name=name,
                is_default=True,
            )
        return user


class RecruiterRegistrationForm(BaseRegistrationForm):
    field_order = [
        "full_name", "username", "email", "password1", "password2", "job_title",
        "company_name", "company_description", "company_website", "company_location", "company_logo",
    ]
    job_title = forms.CharField(max_length=120, label="Your job title")
    company_name = forms.CharField(max_length=150)
    company_description = forms.CharField(widget=forms.Textarea(attrs={"rows": 4}))
    company_website = forms.URLField(required=False)
    company_location = forms.CharField(max_length=120)
    company_logo = forms.ImageField(
        required=False, validators=[validate_logo], help_text="Optional. PNG or JPG, max 2 MB."
    )

    def clean_company_name(self):
        name = self.cleaned_data["company_name"].strip()
        if Company.objects.filter(name__iexact=name).exists():
            raise ValidationError(
                "A company with this name is already registered. Ask an existing recruiter "
                "at that company or an administrator to add you."
            )
        return name

    @transaction.atomic
    def save(self):
        """User, company and recruiter profile are created in one transaction."""
        user = self._create_user()
        company = Company.objects.create(
            name=self.cleaned_data["company_name"],
            description=self.cleaned_data["company_description"].strip(),
            website=self.cleaned_data.get("company_website", ""),
            location=self.cleaned_data["company_location"].strip(),
            logo=self.cleaned_data.get("company_logo") or "",
        )
        RecruiterProfile.objects.create(
            user=user,
            company=company,
            full_name=self.cleaned_data["full_name"].strip(),
            job_title=self.cleaned_data["job_title"].strip(),
        )
        return user
