"""Router tests for src/routers/instance.py."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.events.database import get_db_session
from src.routers.instance import router as instance_router


@pytest.fixture
def app(db):
    app = FastAPI()
    app.include_router(instance_router, prefix="/api/v1/instance")
    app.dependency_overrides[get_db_session] = lambda: db
    yield app
    app.dependency_overrides.clear()


@pytest.fixture
async def client(app):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


class TestInstanceRouter:
    async def test_get_instance_info_from_cache(self, client):
        with patch(
            "src.routers.instance.get_cached_instance_info",
            return_value={"default_org_slug": "cached-org"},
        ):
            response = await client.get("/api/v1/instance/info")

        assert response.status_code == 200
        assert response.json() == {"default_org_slug": "cached-org"}

    async def test_get_instance_info_builds_response(self, client, db, org):
        config = SimpleNamespace(
            hosting_config=SimpleNamespace(frontend_domain="localhost:3000")
        )
        with patch(
            "src.routers.instance.get_cached_instance_info", return_value=None
        ), patch(
            "src.routers.instance.get_sttihub_config", return_value=config
        ), patch(
            "src.routers.instance.set_cached_instance_info"
        ) as mock_set_cache:
            response = await client.get("/api/v1/instance/info")

        assert response.status_code == 200
        assert response.json() == {
            "default_org_slug": org.slug,
            "frontend_domain": "localhost:3000",
            "top_domain": "localhost",
        }
        mock_set_cache.assert_called_once()

    async def test_instance_info_cache_key_is_versioned(self):
        """The key must not collide with the pre-change payload shape."""
        from src.services.orgs.cache import _INSTANCE_INFO_KEY

        assert _INSTANCE_INFO_KEY.endswith(":v3"), (
            "bump the key version whenever the cached instance-info shape changes, "
            "or a rolling deploy will have two builds reading one payload"
        )

    async def test_get_instance_info_falls_back_when_db_lookup_fails(self, client):
        config = SimpleNamespace(
            hosting_config=SimpleNamespace(
                frontend_domain="sttihub-ai.example",
                tenancy="single",
            )
        )
        bad_session = Mock()
        bad_session.exec.side_effect = RuntimeError("db error")

        app = FastAPI()
        app.include_router(instance_router, prefix="/api/v1/instance")
        app.dependency_overrides[get_db_session] = lambda: bad_session

        try:
            with (
                patch(
                    "src.routers.instance.get_cached_instance_info",
                    return_value=None,
                ),
                patch(
                    "src.routers.instance.get_sttihub_config",
                    return_value=config,
                ),
                patch(
                    "src.routers.instance.set_cached_instance_info",
                ),
            ):
                async with AsyncClient(
                    transport=ASGITransport(app=app), base_url="http://test"
                ) as local_client:
                    response = await local_client.get("/api/v1/instance/info")
        finally:
            app.dependency_overrides.clear()

        assert response.status_code == 200
        assert response.json()["default_org_slug"] == "default"
