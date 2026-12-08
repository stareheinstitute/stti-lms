"""The rules of direct upload tickets: single use, owner only, true size, and
the swap of a ticket field for a file on any multipart endpoint."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import APIRouter, Depends, FastAPI, HTTPException, UploadFile
from fastapi.testclient import TestClient

from src.services.utils import direct_upload


class FakeRedis:
    def __init__(self):
        self.values = {}

    def setex(self, key, _seconds, value):
        self.values[key] = value

    def get(self, key):
        return self.values.get(key)

    def delete(self, key):
        return 1 if self.values.pop(key, None) is not None else 0


class FakeStorage:
    def __init__(self):
        self.objects = {}

    def generate_presigned_url(self, _operation, Params, ExpiresIn):
        return f"https://storage.example/{Params['Key']}"

    def head_object(self, Bucket, Key):
        return {"ContentLength": len(self.objects[Key])}

    def download_fileobj(self, _bucket, key, target):
        target.write(self.objects[key])

    def delete_object(self, Bucket, Key):
        self.objects.pop(Key, None)


@pytest.fixture
def storage(monkeypatch):
    fake_storage, fake_redis = FakeStorage(), FakeRedis()
    monkeypatch.setattr(direct_upload, "get_storage_client", lambda: fake_storage)
    monkeypatch.setattr(direct_upload, "get_redis_client", lambda: fake_redis)
    monkeypatch.setattr(direct_upload, "get_s3_bucket_name", lambda: "bucket")
    return fake_storage


def _stage(storage, ticket, content):
    storage.objects[ticket["url"].removeprefix("https://storage.example/")] = content


async def test_ticket_is_single_use_and_belongs_to_its_creator(storage):
    ticket = direct_upload.create_upload_ticket(7, "talk.pdf", 5, "application/pdf")
    _stage(storage, ticket, b"%PDF-")

    with pytest.raises(HTTPException) as other_user:
        await direct_upload.claim_upload(ticket["ticket_id"], 8)
    upload = await direct_upload.claim_upload(ticket["ticket_id"], 7)
    with pytest.raises(HTTPException) as second_use:
        await direct_upload.claim_upload(ticket["ticket_id"], 7)

    assert other_user.value.status_code == 403
    assert upload.file.read() == b"%PDF-"
    assert second_use.value.status_code == 410
    assert storage.objects == {}


async def test_finish_rejects_size_mismatch_and_deletes_the_file(storage):
    ticket = direct_upload.create_upload_ticket(7, "talk.pdf", 5, "application/pdf")
    _stage(storage, ticket, b"much more than five bytes")

    with pytest.raises(HTTPException) as refused:
        await direct_upload.claim_upload(ticket["ticket_id"], 7)

    assert refused.value.status_code == 400
    assert storage.objects == {}


def test_oversize_is_refused_up_front(storage):
    with pytest.raises(HTTPException) as refused:
        direct_upload.create_upload_ticket(7, "film.mp4", 201 * 1024 * 1024, "video/mp4")

    assert refused.value.status_code == 413


def test_ticket_field_reaches_the_endpoint_as_its_file(storage, monkeypatch):
    class User:
        id = 7

    async def current_user(_request, _db_session):
        return User()

    monkeypatch.setattr(direct_upload, "get_current_user", current_user)
    router = APIRouter(dependencies=[Depends(direct_upload.attach_direct_uploads)])

    @router.post("/documents")
    async def receive(document: UploadFile):
        return {"name": document.filename, "body": (await document.read()).decode()}

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[direct_upload.get_db_session] = lambda: None
    ticket = direct_upload.create_upload_ticket(7, "talk.pdf", 5, "application/pdf")
    _stage(storage, ticket, b"%PDF-")

    response = TestClient(app).post(
        "/documents",
        files={"direct_upload__document": (None, ticket["ticket_id"])},
    )

    assert response.json() == {"name": "talk.pdf", "body": "%PDF-"}


def test_orphan_uploads_are_removed_after_a_day(monkeypatch):
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    deleted = []

    class Storage:
        def get_paginator(self, _name):
            return self

        def paginate(self, **_kwargs):
            return [{"Contents": [
                {"Key": "uploads-staging/7/old", "LastModified": now - timedelta(hours=25)},
                {"Key": "uploads-staging/7/new", "LastModified": now - timedelta(hours=1)},
            ]}]

        def delete_object(self, Bucket, Key):
            deleted.append(Key)

    monkeypatch.setattr(direct_upload, "get_storage_client", lambda: Storage())
    monkeypatch.setattr(direct_upload, "get_s3_bucket_name", lambda: "bucket")

    direct_upload.remove_orphan_uploads(now)

    assert deleted == ["uploads-staging/7/old"]
