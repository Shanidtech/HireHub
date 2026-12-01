"""Upload validators and safe upload-path helpers."""
import os
import uuid
import zipfile

from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible

MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_LOGO_SIZE = 2 * 1024 * 1024  # 2 MB
MAX_PICTURE_SIZE = 2 * 1024 * 1024  # 2 MB
RESUME_EXTENSIONS = {".pdf", ".doc", ".docx"}
LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg"}
PICTURE_EXTENSIONS = {".png", ".jpg", ".jpeg"}

PDF_MAGIC = b"%PDF-"
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # legacy .doc (OLE2 container)
ZIP_MAGIC = b"PK\x03\x04"  # .docx is a ZIP container


def _extension(name):
    return os.path.splitext(name or "")[1].lower()


@deconstructible
class UploadPath:
    """Build a collision-free, traversal-safe storage path.

    The original filename is discarded; only a validated extension is kept.
    """

    def __init__(self, folder):
        self.folder = folder

    def __call__(self, instance, filename):
        ext = _extension(filename)
        return f"{self.folder}/{uuid.uuid4().hex}{ext}"

    def __eq__(self, other):
        return isinstance(other, UploadPath) and self.folder == other.folder


def validate_resume(upload):
    """Validate extension, size and real content type of a resume."""
    ext = _extension(upload.name)
    if ext not in RESUME_EXTENSIONS:
        raise ValidationError("Resumes must be PDF, DOC or DOCX files.")
    if upload.size > MAX_RESUME_SIZE:
        raise ValidationError("Resume file is too large (maximum 5 MB).")
    if upload.size == 0:
        raise ValidationError("The uploaded file is empty.")

    upload.seek(0)
    head = upload.read(8)
    upload.seek(0)

    if ext == ".pdf":
        if not head.startswith(PDF_MAGIC):
            raise ValidationError("This file does not look like a valid PDF.")
    elif ext == ".doc":
        if not head.startswith(OLE_MAGIC):
            raise ValidationError("This file does not look like a valid DOC document.")
    elif ext == ".docx":
        if not head.startswith(ZIP_MAGIC):
            raise ValidationError("This file does not look like a valid DOCX document.")
        try:
            with zipfile.ZipFile(upload) as archive:
                names = set(archive.namelist())
        except zipfile.BadZipFile:
            raise ValidationError("This file does not look like a valid DOCX document.")
        finally:
            upload.seek(0)
        if "word/document.xml" not in names or "[Content_Types].xml" not in names:
            raise ValidationError("This file does not look like a valid DOCX document.")


def validate_logo(upload):
    """Validate extension, size and decodability of a company logo."""
    from PIL import Image

    ext = _extension(upload.name)
    if ext not in LOGO_EXTENSIONS:
        raise ValidationError("Logos must be PNG, JPG or JPEG images.")
    if upload.size > MAX_LOGO_SIZE:
        raise ValidationError("Logo file is too large (maximum 2 MB).")
    if upload.size == 0:
        raise ValidationError("The uploaded file is empty.")

    upload.seek(0)
    try:
        with Image.open(upload) as image:
            image.verify()
            fmt = (image.format or "").upper()
    except Exception:
        raise ValidationError("The uploaded file is not a valid image.")
    finally:
        upload.seek(0)
    if fmt not in {"PNG", "JPEG"}:
        raise ValidationError("Logos must be PNG, JPG or JPEG images.")


def validate_profile_picture(upload):
    """Validate extension, size and decodability of a candidate profile picture."""
    from PIL import Image

    ext = _extension(upload.name)
    if ext not in PICTURE_EXTENSIONS:
        raise ValidationError("Profile pictures must be PNG, JPG or JPEG images.")
    if upload.size > MAX_PICTURE_SIZE:
        raise ValidationError("Profile picture is too large (maximum 2 MB).")
    if upload.size == 0:
        raise ValidationError("The uploaded file is empty.")

    upload.seek(0)
    try:
        with Image.open(upload) as image:
            image.verify()
            fmt = (image.format or "").upper()
    except Exception:
        raise ValidationError("The uploaded file is not a valid image.")
    finally:
        upload.seek(0)
    if fmt not in {"PNG", "JPEG"}:
        raise ValidationError("Profile pictures must be PNG, JPG or JPEG images.")


def validate_external_url(value):
    """Validate that a URL starts with http:// or https://."""
    if value and not (value.startswith("http://") or value.startswith("https://")):
        raise ValidationError("URL must start with http:// or https://.")

