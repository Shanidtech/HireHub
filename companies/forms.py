from django import forms
from django.core.exceptions import ValidationError

from accounts.forms import StyledFormMixin

from .models import Company, RecruiterProfile


class CompanyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Company
        fields = ["name", "description", "website", "location", "logo"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        clash = Company.objects.filter(name__iexact=name).exclude(pk=self.instance.pk)
        if clash.exists():
            raise ValidationError("Another company already uses this name.")
        return name


class RecruiterProfileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = RecruiterProfile
        fields = ["full_name", "job_title"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
