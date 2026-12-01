from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import CandidateRegistrationForm, LoginForm, RecruiterRegistrationForm
from .permissions import redirect_for_role


class HireHubLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        # Honour a *safe* ?next=, otherwise send the user to their own dashboard.
        redirect_to = self.get_redirect_url()
        if redirect_to and url_has_allowed_host_and_scheme(
            redirect_to, allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return redirect_to
        return redirect_for_role(self.request.user).url

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect_for_role(request.user)
        return super().dispatch(request, *args, **kwargs)


class HireHubLogoutView(LogoutView):
    """Logout is POST-only (Django 5)."""

    def post(self, request, *args, **kwargs):
        messages.info(request, "You have been signed out.")
        return super().post(request, *args, **kwargs)


def _register(request, form_class, template, welcome):
    if request.user.is_authenticated:
        return redirect_for_role(request.user)
    form = form_class(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, welcome)
        return redirect_for_role(user)
    return render(request, template, {"form": form})


def register_candidate(request):
    return _register(
        request, CandidateRegistrationForm, "accounts/candidate_register.html",
        "Welcome to HireHub! Your candidate account is ready.",
    )


def register_recruiter(request):
    return _register(
        request, RecruiterRegistrationForm, "accounts/recruiter_register.html",
        "Welcome to HireHub! Your company account is ready.",
    )
