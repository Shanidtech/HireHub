from django.contrib import admin

from .models import ApplicationStatusHistory, JobApplication, SavedJob


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ("candidate", "job", "status", "applied_at")
    list_filter = ("status",)
    search_fields = ("candidate__full_name", "job__title", "job__company__name")
    list_select_related = ("candidate", "job", "job__company")


@admin.register(SavedJob)
class SavedJobAdmin(admin.ModelAdmin):
    list_display = ("candidate", "job", "saved_at")
    list_select_related = ("candidate", "job")


@admin.register(ApplicationStatusHistory)
class ApplicationStatusHistoryAdmin(admin.ModelAdmin):
    """Read-only: history is an audit trail."""

    list_display = ("application", "previous_status", "new_status", "changed_by", "changed_at")
    list_filter = ("new_status",)
    list_select_related = ("application", "changed_by")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
