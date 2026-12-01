from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from candidates.models import CandidateProfile
from companies.models import Company, RecruiterProfile
from core.testing import PASSWORD, make_admin, make_candidate, make_company, make_recruiter, pdf_file

User = get_user_model()

CANDIDATE_DATA = {
    "full_name": "Test Person", "username": "testperson", "email": "tp@example.com",
    "password1": PASSWORD, "password2": PASSWORD, "phone": "9876543210", "location": "Kochi",
    "skills": "Python", "education": "B.Sc", "experience_years": 2,
}
RECRUITER_DATA = {
    "full_name": "Rec Person", "username": "recperson", "email": "rp@example.com",
    "password1": PASSWORD, "password2": PASSWORD, "job_title": "HR",
    "company_name": "Acme Fiction", "company_description": "We make things.",
    "company_website": "https://example.com", "company_location": "Kochi",
}


class RegistrationTests(TestCase):
    def test_candidate_registration_creates_user_and_profile_and_logs_in(self):
        response = self.client.post(reverse("accounts:register_candidate"), CANDIDATE_DATA)
        self.assertRedirects(response, reverse("dashboard:candidate"))
        user = User.objects.get(username="testperson")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)  # hashed
        self.assertTrue(CandidateProfile.objects.filter(user=user).exists())

    def test_candidate_registration_with_resume(self):
        data = dict(CANDIDATE_DATA, resume=pdf_file())
        self.client.post(reverse("accounts:register_candidate"), data)
        self.assertTrue(CandidateProfile.objects.get(user__username="testperson").resume)

    def test_duplicate_username_and_email_rejected(self):
        make_candidate(username="testperson")
        response = self.client.post(reverse("accounts:register_candidate"), CANDIDATE_DATA)
        self.assertEqual(response.status_code, 200)
        self.assertIn("username", response.context["form"].errors)

    def test_password_mismatch_leaves_no_records(self):
        data = dict(CANDIDATE_DATA, password2="different")
        self.client.post(reverse("accounts:register_candidate"), data)
        self.assertFalse(User.objects.filter(username="testperson").exists())
        self.assertEqual(CandidateProfile.objects.count(), 0)

    def test_recruiter_registration_creates_company_and_profile(self):
        response = self.client.post(reverse("accounts:register_recruiter"), RECRUITER_DATA)
        self.assertRedirects(response, reverse("dashboard:recruiter"))
        profile = RecruiterProfile.objects.get(user__username="recperson")
        self.assertEqual(profile.company.name, "Acme Fiction")

    def test_cannot_claim_existing_company(self):
        make_company("Acme Fiction")
        response = self.client.post(reverse("accounts:register_recruiter"), RECRUITER_DATA)
        self.assertEqual(response.status_code, 200)
        self.assertIn("company_name", response.context["form"].errors)
        self.assertEqual(Company.objects.filter(name__iexact="acme fiction").count(), 1)
        self.assertFalse(User.objects.filter(username="recperson").exists())


class LoginLogoutTests(TestCase):
    def test_role_based_redirects(self):
        cases = [
            (make_candidate().user, "dashboard:candidate"),
            (make_recruiter().user, "dashboard:recruiter"),
            (make_admin(), "dashboard:admin"),
        ]
        for user, target in cases:
            with self.subTest(user=user.username):
                response = self.client.post(
                    reverse("accounts:login"), {"username": user.username, "password": PASSWORD}
                )
                self.assertRedirects(response, reverse(target))
                self.client.post(reverse("accounts:logout"))

    def test_invalid_login_shows_error(self):
        make_candidate(username="bob")
        response = self.client.post(reverse("accounts:login"), {"username": "bob", "password": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)

    def test_logout_requires_post_and_ends_session(self):
        user = make_candidate().user
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.client.post(reverse("accounts:logout"))
        self.assertRedirects(
            self.client.get(reverse("dashboard:candidate")),
            f"{reverse('accounts:login')}?next={reverse('dashboard:candidate')}",
        )

    def test_unsafe_next_is_ignored(self):
        user = make_candidate().user
        response = self.client.post(
            reverse("accounts:login") + "?next=https://evil.example/",
            {"username": user.username, "password": PASSWORD, "next": "https://evil.example/"},
        )
        self.assertRedirects(response, reverse("dashboard:candidate"))


class AccessControlTests(TestCase):
    def test_anonymous_redirected_from_private_pages(self):
        for name in ["dashboard:candidate", "dashboard:recruiter", "dashboard:admin",
                     "candidates:profile", "jobs:recruiter_list", "applications:recruiter_list"]:
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response["Location"])

    def test_wrong_role_gets_403(self):
        candidate, recruiter = make_candidate().user, make_recruiter().user
        self.client.force_login(candidate)
        for name in ["dashboard:recruiter", "jobs:recruiter_list", "dashboard:admin"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)
        self.client.force_login(recruiter)
        for name in ["dashboard:candidate", "candidates:profile", "applications:my_applications", "dashboard:admin"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)
