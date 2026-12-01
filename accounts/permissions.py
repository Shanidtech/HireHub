"""Role detection and server-side role enforcement.

Roles are derived from data, not stored twice:
  * admin      -> user.is_staff or user.is_superuser
  * recruiter  -> user has a RecruiterProfile
  * candidate  -> user has a CandidateProfile
Registration forms only ever create one kind of profile per user.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

ROLE_CANDIDATE = "candidate"
ROLE_RECRUITER = "recruiter"
ROLE_ADMIN = "admin"


def get_role(user):
    if not user or not user.is_authenticated or not user.is_active:
        return None
    if user.is_staff or user.is_superuser:
        return ROLE_ADMIN
    if hasattr(user, "recruiter_profile"):
        return ROLE_RECRUITER
    if hasattr(user, "candidate_profile"):
        return ROLE_CANDIDATE
    return None


def role_required(role):
    """Require login AND a specific role; wrong role -> HTTP 403."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if get_role(request.user) != role:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


candidate_required = role_required(ROLE_CANDIDATE)
recruiter_required = role_required(ROLE_RECRUITER)
admin_required = role_required(ROLE_ADMIN)


def redirect_for_role(user):
    """Landing page for a freshly authenticated user."""
    role = get_role(user)
    if role == ROLE_ADMIN:
        return redirect("dashboard:admin")
    if role == ROLE_RECRUITER:
        return redirect("dashboard:recruiter")
    if role == ROLE_CANDIDATE:
        return redirect("dashboard:candidate")
    return redirect("jobs:home")
