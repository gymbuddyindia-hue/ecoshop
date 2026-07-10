"""A Django file-storage backend that keeps file bytes in the database.

Selected via STORAGES["default"] when USE_DB_FILE_STORAGE is on. The model is
imported lazily (inside methods) because the storage is instantiated from
settings before the app registry is ready.
"""

from __future__ import annotations

import mimetypes

from django.apps import apps
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


def _model():
    return apps.get_model("filestore", "StoredFile")


@deconstructible
class DatabaseStorage(Storage):
    """Store/retrieve uploaded files as rows in the StoredFile table."""

    def _open(self, name, mode="rb"):
        row = _model().objects.get(name=name)
        return ContentFile(bytes(row.content), name=name)

    def _save(self, name, content):
        content.seek(0)
        data = content.read()
        content_type = (
            getattr(content, "content_type", None)
            or mimetypes.guess_type(name)[0]
            or "application/octet-stream"
        )
        _model().objects.update_or_create(
            name=name,
            defaults={"content": data, "content_type": content_type, "size": len(data)},
        )
        return name

    def exists(self, name):
        return _model().objects.filter(name=name).exists()

    def delete(self, name):
        _model().objects.filter(name=name).delete()

    def size(self, name):
        return _model().objects.get(name=name).size

    def url(self, name):
        # Served by the public files view (see apps/filestore/views.py). The
        # serializer turns this into an absolute URL for the app.
        return f"/files/{name}"

    # Directory listing isn't meaningful for DB storage.
    def listdir(self, path):
        return [], []
