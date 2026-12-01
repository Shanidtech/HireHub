from django.contrib import admin

from .models import Company, RecruiterProfile


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "website", "created_at")
    search_fields = ("name", "location")


@admin.register(RecruiterProfile)
class RecruiterProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "job_title", "company", "user")
    search_fields = ("full_name", "company__name", "user__username")
    list_select_related = ("company", "user")
