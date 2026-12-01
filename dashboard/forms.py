from django import forms
from django.core.exceptions import ValidationError

from accounts.forms import StyledFormMixin
from jobs.models import JobCategory


class CategoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = JobCategory
        fields = ["name", "description"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if JobCategory.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise ValidationError("A category with this name already exists.")
        return name
