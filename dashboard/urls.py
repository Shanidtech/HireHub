from django.urls import path

from . import admin_views as av
from . import views

app_name = "dashboard"

urlpatterns = [
    path("dashboard/", views.home, name="home"),
    path("candidate/dashboard/", views.candidate_dashboard, name="candidate"),
    path("recruiter/dashboard/", views.recruiter_dashboard, name="recruiter"),
    path("recruiter/statistics/", views.recruiter_statistics, name="recruiter_statistics"),
    # Custom admin dashboard (staff only)
    path("manage/", av.overview, name="admin"),
    path("manage/candidates/", av.candidates, name="admin_candidates"),
    path("manage/candidates/<int:pk>/", av.candidate_detail, name="admin_candidate_detail"),
    path("manage/candidates/<int:pk>/toggle/", av.candidate_toggle_active, name="admin_candidate_toggle"),
    path("manage/companies/", av.companies, name="admin_companies"),
    path("manage/companies/<int:pk>/edit/", av.company_edit, name="admin_company_edit"),
    path("manage/companies/<int:pk>/delete/", av.company_delete, name="admin_company_delete"),
    path("manage/recruiters/", av.recruiters, name="admin_recruiters"),
    path("manage/recruiters/<int:pk>/toggle/", av.recruiter_toggle_active, name="admin_recruiter_toggle"),
    path("manage/jobs/", av.jobs, name="admin_jobs"),
    path("manage/jobs/<int:pk>/edit/", av.job_edit, name="admin_job_edit"),
    path("manage/jobs/<int:pk>/publish/", av.job_status, {"action": "publish"}, name="admin_job_publish"),
    path("manage/jobs/<int:pk>/close/", av.job_status, {"action": "close"}, name="admin_job_close"),
    path("manage/jobs/<int:pk>/delete/", av.job_delete, name="admin_job_delete"),
    path("manage/categories/", av.categories, name="admin_categories"),
    path("manage/categories/new/", av.category_create, name="admin_category_create"),
    path("manage/categories/<int:pk>/edit/", av.category_edit, name="admin_category_edit"),
    path("manage/categories/<int:pk>/delete/", av.category_delete, name="admin_category_delete"),
    path("manage/applications/", av.applications, name="admin_applications"),
    path("manage/applications/<int:pk>/", av.application_detail, name="admin_application_detail"),
    path("manage/interviews/", av.interviews, name="admin_interviews"),
    path("manage/history/", av.history, name="admin_history"),
]
