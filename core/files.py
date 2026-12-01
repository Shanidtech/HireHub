"""Shared helper for permission-checked file downloads."""
import mimetypes
import os

from django.http import FileResponse, Http404
from django.utils.text import slugify


def serve_private_file(field_file, download_basename):
    """Stream a stored file as an attachment. Callers must authorise first."""
    if not field_file:
        raise Http404("No file available.")
    try:
        handle = field_file.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("File not found.")
    ext = os.path.splitext(field_file.name)[1].lower()
    filename = f"{slugify(download_basename) or 'file'}{ext}"
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    response = FileResponse(handle, as_attachment=True, filename=filename, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
