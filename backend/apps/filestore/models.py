"""Uploaded files stored as rows in the database.

Used when object storage (S3/R2) isn't configured — the file bytes live in
Postgres, so uploaded photos survive redeploys and instance restarts without any
external storage service. Suitable for small-scale use (a panchayat marketplace);
move to object storage if the volume grows large.
"""

from __future__ import annotations

from django.db import models


class StoredFile(models.Model):
    # The storage "name" (path/key), e.g. listings/12/photo.jpg — unique so a
    # name maps to exactly one blob.
    name = models.CharField(max_length=255, unique=True, db_index=True)
    content = models.BinaryField()
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    size = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name
