from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.forms import StyledFormMixin

from .models import Interview


class InterviewForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Interview
        fields = ["scheduled_at", "mode", "meeting_link", "location", "notes"]
        widgets = {
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {"scheduled_at": "Date and time"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
        self._style_fields()

    def clean_scheduled_at(self):
        when = self.cleaned_data["scheduled_at"]
        # Only enforce "future" when the time is new or has been changed.
        if not self.instance.pk or when != self.instance.scheduled_at:
            if when <= timezone.now():
                raise ValidationError("The interview must be scheduled in the future.")
        return when

    def clean(self):
        cleaned = super().clean()
        mode = cleaned.get("mode")
        if mode == Interview.Mode.ONLINE and not cleaned.get("meeting_link"):
            self.add_error("meeting_link", "A meeting link is required for online interviews.")
        if mode == Interview.Mode.OFFLINE and not (cleaned.get("location") or "").strip():
            self.add_error("location", "A location is required for offline interviews.")
        return cleaned
