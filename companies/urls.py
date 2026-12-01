from django.urls import path

from . import views

app_name = "companies"

urlpatterns = [
    path("recruiter/company/", views.profile, name="profile"),
    path("companies/<int:pk>/logo/", views.company_logo, name="logo"),
]
