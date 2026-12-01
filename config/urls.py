"""Root URL configuration for HireHub."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Django's built-in admin (superuser tooling / raw data access).
    path("django-admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("jobs.urls")),
    path("", include("candidates.urls")),
    path("", include("companies.urls")),
    path("", include("applications.urls")),
    path("", include("interviews.urls")),
    path("", include("dashboard.urls")),
]

handler403 = "core.views.error_403"
handler404 = "core.views.error_404"
handler500 = "core.views.error_500"
