from django.contrib import admin

from .models import Job, JobCategory


@admin.register(JobCategory)
class JobCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "created_at")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "category", "status", "job_type", "work_mode", "application_deadline")
    list_filter = ("status", "job_type", "work_mode", "category")
    search_fields = ("title", "company__name", "location")
    list_select_related = ("company", "category")
