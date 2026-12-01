from django.contrib import admin

from .models import Interview


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ("application", "scheduled_at", "mode", "status", "scheduled_by")
    list_filter = ("status", "mode")
    list_select_related = ("application", "application__candidate", "application__job", "scheduled_by")
