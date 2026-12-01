import shutil
import tempfile

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from applications.models import SavedJob
from core.testing import (
    docx_file, make_admin, make_application, make_candidate, make_job, make_recruiter, pdf_file,
)
from core.validators import MAX_RESUME_SIZE, validate_resume

TMP_MEDIA = tempfile.mkdtemp(prefix="hirehub-test-media-")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class CandidateTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.cand = make_candidate()
        self.client.force_login(self.cand.user)

    def test_profile_update_only_affects_own_profile(self):
        other = make_candidate()
        self.client.post(reverse("candidates:profile"), {
            "full_name": "New Name", "phone": "9999999999", "location": "Delhi",
            "skills": "Go", "education": "MBA", "experience_years": 4,
        })
        self.cand.refresh_from_db(); other.refresh_from_db()
        self.assertEqual(self.cand.full_name, "New Name")
        self.assertNotEqual(other.full_name, "New Name")

    def test_resume_upload_replace_and_remove(self):
        self.client.post(
            reverse("candidates:resume"),
            {"upload_resume": "1", "file": pdf_file(), "display_name": "Backend CV"},
        )
        self.cand.refresh_from_db()
        first_obj = self.cand.resumes.get(display_name="Backend CV")
        first = first_obj.file.name
        self.assertTrue(first.startswith("resumes/") and first.endswith(".pdf"))
        self.assertTrue(first_obj.is_default)
        self.assertEqual(self.cand.resume.name, first)

        self.client.post(
            reverse("candidates:resume"),
            {"upload_resume": "1", "file": docx_file(), "display_name": "Fullstack CV", "make_default": "on"},
        )
        self.cand.refresh_from_db()
        second_obj = self.cand.resumes.get(display_name="Fullstack CV")
        first_obj.refresh_from_db()
        self.assertNotEqual(second_obj.file.name, first)
        self.assertTrue(second_obj.file.name.endswith(".docx"))
        self.assertTrue(second_obj.is_default)
        self.assertFalse(first_obj.is_default)
        self.assertEqual(self.cand.resume.name, second_obj.file.name)

        self.client.post(reverse("candidates:resume_rename", args=[first_obj.pk]), {"display_name": "Renamed CV"})
        first_obj.refresh_from_db()
        self.assertEqual(first_obj.display_name, "Renamed CV")

        self.client.post(reverse("candidates:resume_set_default", args=[first_obj.pk]))
        first_obj.refresh_from_db()
        second_obj.refresh_from_db()
        self.cand.refresh_from_db()
        self.assertTrue(first_obj.is_default)
        self.assertFalse(second_obj.is_default)
        self.assertEqual(self.cand.resume.name, first_obj.file.name)

        dl = self.client.get(reverse("candidates:candidate_resume_download", args=[first_obj.pk]))
        self.assertEqual(dl.status_code, 200)
        self.assertIn("attachment", dl["Content-Disposition"])
        b"".join(dl.streaming_content)
        for closer in getattr(dl, "_resource_closers", ()):
            closer()

        self.client.post(reverse("candidates:resume_delete", args=[first_obj.pk]))
        self.cand.refresh_from_db()
        second_obj.refresh_from_db()
        self.assertEqual(self.cand.resumes.count(), 1)
        self.assertTrue(second_obj.is_default)
        self.assertEqual(self.cand.resume.name, second_obj.file.name)

        self.client.post(reverse("candidates:resume_delete", args=[second_obj.pk]))
        self.cand.refresh_from_db()
        self.assertEqual(self.cand.resumes.count(), 0)
        self.assertFalse(self.cand.resume)

    def test_legacy_resume_remove_preserves_saved_resumes(self):
        self.client.post(
            reverse("candidates:resume"),
            {"upload_resume": "1", "file": pdf_file(), "display_name": "Keep Me"},
        )
        self.client.post(reverse("candidates:resume_remove"))
        self.cand.refresh_from_db()
        self.assertFalse(self.cand.resume)
        self.assertEqual(self.cand.resumes.count(), 1)
        saved = self.cand.resumes.first()
        self.assertTrue(saved.file.storage.exists(saved.file.name))

    def test_saved_jobs_toggle_and_uniqueness(self):
        job = make_job()
        url = reverse("candidates:toggle_save", args=[job.pk])
        self.client.post(url)
        self.assertEqual(SavedJob.objects.filter(candidate=self.cand, job=job).count(), 1)
        self.client.post(url)
        self.assertEqual(SavedJob.objects.count(), 0)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_cannot_save_closed_job(self):
        job = make_job(status="closed")
        self.client.post(reverse("candidates:toggle_save", args=[job.pk]))
        self.assertEqual(SavedJob.objects.count(), 0)

    def test_saved_list_shows_only_own(self):
        mine, theirs = make_job(title="Mine"), make_job(title="Theirs")
        SavedJob.objects.create(candidate=self.cand, job=mine)
        SavedJob.objects.create(candidate=make_candidate(), job=theirs)
        response = self.client.get(reverse("candidates:saved_jobs"))
        self.assertContains(response, "Mine")
        self.assertNotContains(response, "Theirs")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ResumeValidationTests(TestCase):
    def test_valid_pdf_and_docx(self):
        validate_resume(pdf_file())
        validate_resume(docx_file())

    def test_rejects_wrong_extension(self):
        with self.assertRaises(ValidationError):
            validate_resume(SimpleUploadedFile("cv.exe", b"%PDF-1.4 whatever"))

    def test_rejects_spoofed_content(self):
        with self.assertRaises(ValidationError):
            validate_resume(SimpleUploadedFile("cv.pdf", b"MZ\x90\x00 not really a pdf"))
        with self.assertRaises(ValidationError):
            validate_resume(SimpleUploadedFile("cv.docx", b"PK\x03\x04 but not a real docx"))

    def test_rejects_oversize(self):
        with self.assertRaises(ValidationError):
            validate_resume(pdf_file(size=MAX_RESUME_SIZE + 1))

    def test_rejects_empty(self):
        with self.assertRaises(ValidationError):
            validate_resume(SimpleUploadedFile("cv.pdf", b""))

    def test_invalid_upload_is_handled_safely_via_view(self):
        cand = make_candidate()
        self.client.force_login(cand.user)
        response = self.client.post(
            reverse("candidates:resume"),
            {"upload_resume": "1", "file": SimpleUploadedFile("cv.txt", b"hello")},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("file", response.context["upload_form"].errors)
        cand.refresh_from_db()
        self.assertFalse(cand.resume)
        self.assertEqual(cand.resumes.count(), 0)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ResumeDownloadPermissionTests(TestCase):
    def setUp(self):
        self.cand = make_candidate(resume=True)
        self.job = make_job()
        self.app = make_application(self.cand, self.job)
        self.profile_url = reverse("candidates:resume_download", args=[self.cand.pk])

    def test_owner_can_download(self):
        self.client.force_login(self.cand.user)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])

    def test_anonymous_redirected(self):
        self.assertEqual(self.client.get(self.profile_url).status_code, 302)

    def test_other_candidate_forbidden(self):
        self.client.force_login(make_candidate().user)
        self.assertEqual(self.client.get(self.profile_url).status_code, 403)

    def test_unrelated_recruiter_forbidden_related_allowed(self):
        self.client.force_login(make_recruiter().user)
        self.assertEqual(self.client.get(self.profile_url).status_code, 403)
        self.client.force_login(make_recruiter(self.job.company).user)
        self.assertEqual(self.client.get(self.profile_url).status_code, 200)

    def test_admin_allowed(self):
        self.client.force_login(make_admin())
        self.assertEqual(self.client.get(self.profile_url).status_code, 200)

    def test_media_not_exposed_by_url(self):
        self.client.force_login(self.cand.user)
        self.assertEqual(self.client.get("/media/" + self.cand.resume.name).status_code, 404)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ProfilePicturePermissionTests(TestCase):
    def setUp(self):
        import io
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (20, 20), "purple").save(buf, "PNG")
        self.cand = make_candidate()
        self.cand.profile_picture.save("avatar.png", SimpleUploadedFile("avatar.png", buf.getvalue()), save=True)
        self.job = make_job()
        make_application(self.cand, self.job)
        self.pic_url = reverse("candidates:profile_picture", args=[self.cand.pk])

    def test_anonymous_redirected(self):
        response = self.client.get(self.pic_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_owner_allowed_with_private_headers(self):
        self.client.force_login(self.cand.user)
        response = self.client.get(self.pic_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("private", response["Cache-Control"])

    def test_other_candidate_forbidden(self):
        self.client.force_login(make_candidate().user)
        self.assertEqual(self.client.get(self.pic_url).status_code, 403)

    def test_unrelated_recruiter_forbidden_related_allowed(self):
        self.client.force_login(make_recruiter().user)
        self.assertEqual(self.client.get(self.pic_url).status_code, 403)
        self.client.force_login(make_recruiter(self.job.company).user)
        self.assertEqual(self.client.get(self.pic_url).status_code, 200)

    def test_admin_allowed(self):
        self.client.force_login(make_admin())
        self.assertEqual(self.client.get(self.pic_url).status_code, 200)
