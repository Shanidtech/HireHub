from django.urls import path

from . import views

app_name = "candidates"

urlpatterns = [
    path("candidate/profile/", views.profile, name="profile"),
    path("candidate/<int:pk>/picture/", views.profile_picture, name="profile_picture"),
    path("candidate/resume/", views.resume, name="resume"),
    path("candidate/resume/<int:pk>/set-default/", views.resume_set_default, name="resume_set_default"),
    path("candidate/resume/<int:pk>/rename/", views.resume_rename, name="resume_rename"),
    path("candidate/resume/<int:pk>/delete/", views.resume_delete, name="resume_delete"),
    path("candidate/resume/<int:pk>/download/", views.candidate_resume_download, name="candidate_resume_download"),
    path("candidate/resume/remove/", views.resume_remove, name="resume_remove"),
    path("candidate/<int:pk>/resume/download/", views.resume_download, name="resume_download"),
    path("candidate/saved/", views.saved_jobs, name="saved_jobs"),
    path("jobs/<int:pk>/save/", views.toggle_save, name="toggle_save"),
]

