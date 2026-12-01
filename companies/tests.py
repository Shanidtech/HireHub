import io
import shutil
import tempfile

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from core.testing import make_company, make_job, make_recruiter
from core.validators import validate_logo

TMP_MEDIA = tempfile.mkdtemp(prefix="hirehub-test-media-")


def image_file(name="logo.png", fmt="PNG", size=(20, 20)):
    buffer = io.BytesIO()
    Image.new("RGB", size, "teal").save(buffer, fmt)
    return SimpleUploadedFile(name, buffer.getvalue())


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class CompanyTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def test_logo_validation(self):
        validate_logo(image_file())
        validate_logo(image_file("l.jpg", "JPEG"))
        with self.assertRaises(ValidationError):
            validate_logo(SimpleUploadedFile("l.png", b"not an image"))
        with self.assertRaises(ValidationError):
            validate_logo(image_file("l.gif", "GIF"))
        with self.assertRaises(ValidationError):
            validate_logo(SimpleUploadedFile("l.png", b"0" * (3 * 1024 * 1024)))
        with self.assertRaises(ValidationError):
            validate_logo(SimpleUploadedFile("l.png", b""))

    def test_recruiter_updates_own_company_and_logo(self):
        rec = make_recruiter()
        self.client.force_login(rec.user)
        response = self.client.post(reverse("companies:profile"), {
            "company-name": "Renamed Co", "company-description": "New text", "company-website": "",
            "company-location": "Pune", "company-logo": image_file(),
            "me-full_name": "R Person", "me-job_title": "Head of HR",
        })
        self.assertRedirects(response, reverse("companies:profile"))
        rec.company.refresh_from_db()
        self.assertEqual(rec.company.name, "Renamed Co")
        self.assertTrue(rec.company.logo)
        self.assertEqual(self.client.get(reverse("companies:logo", args=[rec.company.pk])).status_code, 200)

    def test_cannot_rename_to_existing_company(self):
        make_company("Taken Inc")
        rec = make_recruiter()
        self.client.force_login(rec.user)
        response = self.client.post(reverse("companies:profile"), {
            "company-name": "taken inc", "company-description": "x", "company-location": "Pune",
            "me-full_name": "R", "me-job_title": "HR",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("name", response.context["company_form"].errors)

    def test_logo_endpoint_404_without_logo(self):
        self.assertEqual(self.client.get(reverse("companies:logo", args=[make_company().pk])).status_code, 404)

    def test_company_with_jobs_cannot_be_deleted(self):
        job = make_job()
        with self.assertRaises(ProtectedError):
            job.company.delete()
