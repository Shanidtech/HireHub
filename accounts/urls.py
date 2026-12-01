from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.HireHubLoginView.as_view(), name="login"),
    path("logout/", views.HireHubLogoutView.as_view(), name="logout"),
    path("register/candidate/", views.register_candidate, name="register_candidate"),
    path("register/recruiter/", views.register_recruiter, name="register_recruiter"),
]
