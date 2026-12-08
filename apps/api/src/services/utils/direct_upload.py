"""Large files go from the browser straight to storage.

A serverless function accepts only a few megabytes per request, so the browser
asks for a ticket, PUTs the file to the storage URL in that ticket, then sends
the usual form with ``direct_upload__<field>=<ticket_id>`` in place of the file.
:func:`attach_direct_uploads` turns that back into an ordinary upload before the
endpoint runs, so every endpoint keeps its own permission, type, size and
content checks and needs no code for this.

A ticket works once, for the user who asked for it, for ten minutes. Staged
files that are never claimed are removed by the scheduled cleanup.
"""

import asyncio
import json
import tempfile
import uuid
from datetime import datetime, timedelta, timezone

from botocore.exceptions import ClientError
from fastapi import Depends, HTTPException, Request
from sqlmodel.ext.asyncio.session import AsyncSession
from starlette.datastructures import FormData, Headers, UploadFile

from src.core.events.database import get_db_session
from src.core.redis import get_redis_client
from src.security.auth import get_current_user
from src.security.file_validation import max_size_for_extension
from src.services.courses.transfer.storage_utils import (
    get_s3_bucket_name,
    get_storage_client,
)

FORM_FIELD_PREFIX = "direct_upload__"
STAGING_PREFIX = "uploads-staging/"
TICKET_SECONDS = 600
ORPHAN_AGE = timedelta(hours=24)
# A claimed file is copied to the function's temporary disk (500 MB on Vercel)
# and staged there once more on its way to its final key.
MAX_DIRECT_UPLOAD_BYTES = 200 * 1024 * 1024


def _ticket_key(ticket_id: str) -> str:
    return f"direct_upload:{ticket_id}"


def _storage_and_tickets():
    storage, tickets = get_storage_client(), get_redis_client()
    if storage is None or tickets is None:
        raise HTTPException(status_code=409, detail="Direct upload is not available")
    return storage, tickets


def create_upload_ticket(user_id: int, filename: str, size: int, mime: str) -> dict:
    """Return ``{ticket_id, url}``: a PUT to ``url`` stores exactly ``size``
    bytes of type ``mime``. Refuses blocked types and oversized files before
    anything is sent."""
    storage, tickets = _storage_and_tickets()
    # SVG and any other type no endpoint accepts have no size allowance.
    limit = min(max_size_for_extension(filename.rsplit(".", 1)[-1]), MAX_DIRECT_UPLOAD_BYTES)
    if not limit:
        raise HTTPException(status_code=415, detail="File type not allowed")
    if not 0 < size <= limit:
        raise HTTPException(status_code=413, detail=f"File too large (> {limit / 1024 / 1024:.1f}MB)")

    ticket_id = uuid.uuid4().hex
    key = f"{STAGING_PREFIX}{user_id}/{ticket_id}"
    url = storage.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": get_s3_bucket_name(),
            "Key": key,
            "ContentType": mime,
            "ContentLength": size,
        },
        ExpiresIn=TICKET_SECONDS,
    )
    ticket = {"user_id": user_id, "key": key, "filename": filename, "size": size, "mime": mime}
    tickets.setex(_ticket_key(ticket_id), TICKET_SECONDS, json.dumps(ticket))
    return {"ticket_id": ticket_id, "url": url}


def _download_staged(storage, ticket: dict) -> UploadFile:
    """Fetch the staged file and delete it, whether or not it matches."""
    bucket, key = get_s3_bucket_name(), ticket["key"]
    try:
        stored_size = storage.head_object(Bucket=bucket, Key=key)["ContentLength"]
        if stored_size != ticket["size"]:
            raise HTTPException(status_code=400, detail="Uploaded file does not match its ticket")
        body = tempfile.SpooledTemporaryFile(max_size=1024 * 1024)
        storage.download_fileobj(bucket, key, body)
    except ClientError:
        raise HTTPException(status_code=400, detail="The file was not uploaded")
    finally:
        storage.delete_object(Bucket=bucket, Key=key)
    body.seek(0)
    return UploadFile(
        file=body,
        filename=ticket["filename"],
        size=ticket["size"],
        headers=Headers({"content-type": ticket["mime"]}),
    )


async def claim_upload(ticket_id: str, user_id: int) -> UploadFile:
    """Use up a ticket and return the file uploaded with it."""
    storage, tickets = _storage_and_tickets()
    raw = tickets.get(_ticket_key(ticket_id))
    if raw is None:
        raise HTTPException(status_code=410, detail="The upload ticket has expired or was used")
    ticket = json.loads(raw)
    if ticket["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="This upload belongs to another user")
    # Only the request that removes the ticket may use it.
    if not tickets.delete(_ticket_key(ticket_id)):
        raise HTTPException(status_code=410, detail="The upload ticket has expired or was used")
    return await asyncio.to_thread(_download_staged, storage, ticket)


async def attach_direct_uploads(
    request: Request, db_session: AsyncSession = Depends(get_db_session)
) -> None:
    """Router dependency: replace ticket fields in a multipart form with the
    files they stand for. FastAPI reads the endpoint's file parameters from
    this same form object after dependencies have run."""
    if not request.headers.get("content-type", "").startswith("multipart/form-data"):
        return
    form: FormData = await request.form()
    ticket_fields = [name for name in form.keys() if name.startswith(FORM_FIELD_PREFIX)]
    if not ticket_fields:
        return
    user = await get_current_user(request, db_session)
    user_id = getattr(user, "id", 0)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    for name in ticket_fields:
        upload = await claim_upload(str(form[name]), user_id)
        field = name.removeprefix(FORM_FIELD_PREFIX)
        # FormData has no public way to add an item. Appending to the list also
        # means the form closes the temporary file when the request ends.
        form._list.append((field, upload))
        form._dict[field] = upload


def remove_orphan_uploads(now: datetime) -> int:
    """Delete staged files nobody claimed within a day. Returns how many."""
    storage = get_storage_client()
    if storage is None:
        return 0
    bucket = get_s3_bucket_name()
    cutoff = now.replace(tzinfo=now.tzinfo or timezone.utc) - ORPHAN_AGE
    removed = 0
    for page in storage.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=STAGING_PREFIX):
        for item in page.get("Contents", []):
            if item["LastModified"] < cutoff:
                storage.delete_object(Bucket=bucket, Key=item["Key"])
                removed += 1
    return removed
