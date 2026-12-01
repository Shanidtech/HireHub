"""Friendly error pages."""
from django.shortcuts import render


def error_403(request, exception=None):
    return render(request, "errors/403.html", status=403)


def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def error_500(request):
    # 500.html is standalone (no context processors / template inheritance)
    # so it still renders when the failure is in shared code.
    return render(request, "errors/500.html", status=500)
