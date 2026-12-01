"""Template context: role detection and role-specific navigation items."""
from django.urls import reverse

from accounts.permissions import get_role

CANDIDATE_NAV = [
    ("Overview", "dashboard:candidate", "bi-speedometer2", ("dashboard:candidate",)),
    ("Find Jobs", "jobs:list", "bi-search", ("jobs:list", "jobs:detail")),
    ("My Applications", "applications:my_applications", "bi-file-earmark-text",
     ("applications:my_applications", "applications:my_application_detail", "applications:apply")),
    ("Interviews", "interviews:candidate_list", "bi-calendar-event", ("interviews:candidate_list",)),
    ("Saved Jobs", "candidates:saved_jobs", "bi-bookmark-heart", ("candidates:saved_jobs",)),
    ("My Profile", "candidates:profile", "bi-person-circle", ("candidates:profile",)),
    ("Resume", "candidates:resume", "bi-file-earmark-person", ("candidates:resume",)),
]

RECRUITER_NAV = [
    ("Overview", "dashboard:recruiter", "bi-speedometer2", ("dashboard:recruiter",)),
    ("Company Profile", "companies:profile", "bi-building", ("companies:profile",)),
    ("Jobs", "jobs:recruiter_list", "bi-briefcase",
     ("jobs:recruiter_list", "jobs:create", "jobs:edit", "jobs:delete")),
    ("Applicants", "applications:recruiter_list", "bi-people",
     ("applications:recruiter_list", "applications:recruiter_detail")),
    ("Interviews", "interviews:recruiter_list", "bi-calendar-event",
     ("interviews:recruiter_list", "interviews:schedule", "interviews:edit")),
    ("Statistics", "dashboard:recruiter_statistics", "bi-bar-chart", ("dashboard:recruiter_statistics",)),
]

ADMIN_NAV = [
    ("Overview", "dashboard:admin", "bi-speedometer2", ("dashboard:admin",)),
    ("Candidates", "dashboard:admin_candidates", "bi-person-lines-fill",
     ("dashboard:admin_candidates", "dashboard:admin_candidate_detail")),
    ("Companies", "dashboard:admin_companies", "bi-building",
     ("dashboard:admin_companies", "dashboard:admin_company_edit", "dashboard:admin_company_delete")),
    ("Recruiters", "dashboard:admin_recruiters", "bi-person-badge", ("dashboard:admin_recruiters",)),
    ("Jobs", "dashboard:admin_jobs", "bi-briefcase",
     ("dashboard:admin_jobs", "dashboard:admin_job_edit", "dashboard:admin_job_delete")),
    ("Categories", "dashboard:admin_categories", "bi-tags",
     ("dashboard:admin_categories", "dashboard:admin_category_create",
      "dashboard:admin_category_edit", "dashboard:admin_category_delete")),
    ("Applications", "dashboard:admin_applications", "bi-file-earmark-text",
     ("dashboard:admin_applications", "dashboard:admin_application_detail")),
    ("Interviews", "dashboard:admin_interviews", "bi-calendar-event", ("dashboard:admin_interviews",)),
    ("Status History", "dashboard:admin_history", "bi-clock-history", ("dashboard:admin_history",)),
]


def _build(items, current):
    return [
        {"label": label, "url": reverse(name), "icon": icon, "active": current in active_names}
        for label, name, icon, active_names in items
    ]


def navigation(request):
    user = getattr(request, "user", None)
    role = get_role(user) if user is not None and user.is_authenticated else None
    match = getattr(request, "resolver_match", None)
    current = ""
    if match is not None and match.url_name:
        current = f"{match.namespace}:{match.url_name}" if match.namespace else match.url_name

    items = []
    if role == "candidate":
        items = _build(CANDIDATE_NAV, current)
    elif role == "recruiter":
        items = _build(RECRUITER_NAV, current)
    elif role == "admin":
        items = _build(ADMIN_NAV, current)
    return {"user_role": role, "sidebar_items": items}
