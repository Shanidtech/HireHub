from django.urls import path

from . import views

app_name = "interviews"

urlpatterns = [
    path("recruiter/interviews/", views.recruiter_list, name="recruiter_list"),
    path("recruiter/applications/<int:application_pk>/interviews/new/", views.schedule, name="schedule"),
    path("recruiter/interviews/<int:pk>/edit/", views.edit, name="edit"),
    path("recruiter/interviews/<int:pk>/cancel/", views.cancel, name="cancel"),
    path("recruiter/interviews/<int:pk>/complete/", views.complete, name="complete"),
    path("candidate/interviews/", views.candidate_list, name="candidate_list"),
]
