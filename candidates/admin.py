from django.contrib import admin

from .models import CandidateProfile, CandidateResume


@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "user", "location", "experience_years", "created_at")
    search_fields = ("full_name", "user__username", "user__email", "skills")
    list_select_related = ("user",)


@admin.register(CandidateResume)
class CandidateResumeAdmin(admin.ModelAdmin):
    list_display = ("display_name", "candidate", "is_default", "created_at")
    list_filter = ("is_default",)
    search_fields = ("display_name", "candidate__full_name", "candidate__user__username")
    list_select_related = ("candidate", "candidate__user")

