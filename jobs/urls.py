from django.urls import path

from . import views

app_name = "jobs"

urlpatterns = [
    # Public portal
    path("", views.home, name="home"),
    path("jobs/", views.job_list, name="list"),
    path("jobs/<int:pk>/", views.job_detail, name="detail"),
    # Recruiter job management
    path("recruiter/jobs/", views.recruiter_job_list, name="recruiter_list"),
    path("recruiter/jobs/new/", views.job_create, name="create"),
    path("recruiter/jobs/<int:pk>/edit/", views.job_edit, name="edit"),
    path("recruiter/jobs/<int:pk>/publish/", views.job_publish, name="publish"),
    path("recruiter/jobs/<int:pk>/close/", views.job_close, name="close"),
    path("recruiter/jobs/<int:pk>/delete/", views.job_delete, name="delete"),
    path("recruiter/categories/create/",views.category_create,name="category_create",),

]
