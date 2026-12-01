from django.urls import path

from . import views

app_name = "applications"

urlpatterns = [
    # Candidate
    path("jobs/<int:pk>/apply/", views.apply, name="apply"),
    path("candidate/applications/", views.my_applications, name="my_applications"),
    path("candidate/applications/<int:pk>/", views.my_application_detail, name="my_application_detail"),
    path("candidate/applications/<int:pk>/withdraw/", views.withdraw, name="withdraw"),
    # Shared (permission-checked inside the view)
    path("applications/<int:pk>/resume/", views.resume_download, name="resume_download"),
    # Recruiter
    path("recruiter/applications/", views.recruiter_list, name="recruiter_list"),
    path("recruiter/applications/<int:pk>/", views.recruiter_detail, name="recruiter_detail"),
    path("recruiter/applications/<int:pk>/status/", views.update_status, name="update_status"),
]
