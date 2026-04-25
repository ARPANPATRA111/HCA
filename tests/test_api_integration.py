"""
Integration tests for API endpoints.
"""

import pytest
import pytest_asyncio


@pytest.mark.asyncio
class TestHealthEndpoint:
    async def test_health_check(self, client):
        resp = await client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data


@pytest.mark.asyncio
class TestAuthEndpoints:
    async def test_register_and_login(self, client, test_user_data):
        # Register
        resp = await client.post("/api/v1/auth/register", json=test_user_data)
        assert resp.status_code in (200, 201)
        data = resp.json()
        assert "access_token" in data
        assert "user" in data
        token = data["access_token"]

        # Get profile
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        profile = resp.json()
        assert profile["email"] == test_user_data["email"]

        # Login
        resp = await client.post(
            "/api/v1/auth/login",
            json={
                "email": test_user_data["email"],
                "password": test_user_data["password"],
            },
        )
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    async def test_login_invalid_credentials(self, client):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nouser@test.com", "password": "wrong"},
        )
        assert resp.status_code in (401, 404)

    async def test_protected_route_without_token(self, client):
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code in (401, 403)


@pytest.mark.asyncio
class TestDocumentEndpoints:
    async def test_list_documents_requires_auth(self, client):
        resp = await client.get("/api/v1/documents")
        assert resp.status_code in (401, 403)

    async def test_list_documents_with_auth(self, client, test_user_data):
        # Register first
        reg = await client.post("/api/v1/auth/register", json=test_user_data)
        token = reg.json()["access_token"]

        resp = await client.get(
            "/api/v1/documents",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200


@pytest.mark.asyncio
class TestQueryEndpoints:
    async def test_query_requires_auth(self, client):
        resp = await client.post("/api/v1/queries", json={"question": "test"})
        assert resp.status_code in (401, 403)
