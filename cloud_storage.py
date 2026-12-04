"""
Snapshot storage for incident evidence.

Backends
--------
gcs   : Google Cloud Storage. Used when GCS_BUCKET is set. Authenticates with
        the Cloud Run service account through the metadata server, using the
        plain JSON API over HTTPS (no extra Python package required).
local : A folder on disk. Used only when running on a developer machine.
none  : Running on Cloud Run without a bucket. Snapshots are not stored.
"""

import logging
import os
import threading
import time
from pathlib import Path
from urllib.parse import quote

import requests


logger = logging.getLogger("CloudStorage")

BASE_DIR = Path(__file__).resolve().parent

GCS_BUCKET = os.getenv("GCS_BUCKET", "").strip()

LOCAL_DIR = Path(
    os.getenv("INCIDENT_LOCAL_DIR", str(BASE_DIR / "incident_snapshots"))
)

METADATA_TOKEN_URL = (
    "http://metadata.google.internal/computeMetadata/v1/"
    "instance/service-accounts/default/token"
)

REQUEST_TIMEOUT = 10

_token_lock = threading.Lock()
_token_value = None
_token_expiry = 0.0


# ============================================================
# BACKEND SELECTION
# ============================================================

def backend_name():
    if GCS_BUCKET:
        return "gcs"

    # K_SERVICE exists only on Cloud Run.
    if os.getenv("K_SERVICE"):
        return "none"

    return "local"


# ============================================================
# GOOGLE CLOUD AUTHENTICATION
# ============================================================

def _access_token():
    global _token_value
    global _token_expiry

    with _token_lock:
        if _token_value and time.time() < _token_expiry - 60:
            return _token_value

        response = requests.get(
            METADATA_TOKEN_URL,
            headers={"Metadata-Flavor": "Google"},
            timeout=5
        )
        response.raise_for_status()

        data = response.json()

        _token_value = data["access_token"]
        _token_expiry = time.time() + int(data.get("expires_in", 300))

        return _token_value


# ============================================================
# UPLOAD
# ============================================================

def upload(object_name, data, content_type="image/jpeg"):
    """
    Store bytes and return (backend, object_name).
    Returns (None, None) when the snapshot could not be stored.
    """

    backend = backend_name()

    try:
        if backend == "gcs":
            url = (
                "https://storage.googleapis.com/upload/storage/v1/b/"
                f"{quote(GCS_BUCKET, safe='')}/o"
            )

            response = requests.post(
                url,
                params={
                    "uploadType": "media",
                    "name": object_name
                },
                headers={
                    "Authorization": f"Bearer {_access_token()}",
                    "Content-Type": content_type
                },
                data=data,
                timeout=REQUEST_TIMEOUT
            )

            if response.status_code not in (200, 201):
                logger.error(
                    "Cloud Storage upload failed. HTTP %s",
                    response.status_code
                )
                return None, None

            return "gcs", object_name

        if backend == "local":
            target = LOCAL_DIR / object_name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

            return "local", object_name

        logger.warning(
            "No storage configured (set GCS_BUCKET). Snapshot not stored."
        )
        return None, None

    except Exception:
        logger.exception("Snapshot upload failed.")
        return None, None


# ============================================================
# DOWNLOAD
# ============================================================

def download(backend, object_name):
    """Return snapshot bytes, or None when unavailable."""

    if not object_name:
        return None

    try:
        if backend == "gcs":
            if not GCS_BUCKET:
                return None

            url = (
                "https://storage.googleapis.com/storage/v1/b/"
                f"{quote(GCS_BUCKET, safe='')}/o/"
                f"{quote(object_name, safe='')}"
            )

            response = requests.get(
                url,
                params={"alt": "media"},
                headers={
                    "Authorization": f"Bearer {_access_token()}"
                },
                timeout=REQUEST_TIMEOUT
            )

            if response.status_code != 200:
                logger.error(
                    "Cloud Storage download failed. HTTP %s",
                    response.status_code
                )
                return None

            return response.content

        if backend == "local":
            target = (LOCAL_DIR / object_name).resolve()

            # Never read outside the snapshot folder.
            if LOCAL_DIR.resolve() not in target.parents:
                return None

            if not target.is_file():
                return None

            return target.read_bytes()

    except Exception:
        logger.exception("Snapshot download failed.")

    return None