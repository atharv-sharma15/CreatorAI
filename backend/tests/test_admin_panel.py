import pytest
from httpx import AsyncClient

from app.core.config import get_settings


@pytest.mark.asyncio
async def test_admin_panel_access_control_and_user_management(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAILS", "owner@creatorpay.ai")
    get_settings.cache_clear()

    # 1. Register admin & normal creator
    admin_reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Owner Admin", "email": "owner@creatorpay.ai", "password": "Creator@2026"},
    )
    assert admin_reg.status_code == 201
    assert admin_reg.json()["data"]["user"]["is_admin"] is True
    admin_headers = {"Authorization": f"Bearer {admin_reg.json()['data']['access_token']}"}

    creator_reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Creator One", "email": "creator1@gmail.com", "password": "Creator@2026"},
    )
    assert creator_reg.status_code == 201
    assert creator_reg.json()["data"]["user"]["is_admin"] is False
    creator_id = creator_reg.json()["data"]["user"]["id"]
    creator_headers = {"Authorization": f"Bearer {creator_reg.json()['data']['access_token']}"}

    # 2. Creator can update their own profile (name, phone, upi_id)
    prof = await client.put(
        "/api/v1/auth/me",
        headers=creator_headers,
        json={"name": "Creator Priya", "phone": "+919876543210", "upi_id": "priya@okicici"},
    )
    assert prof.status_code == 200, prof.text
    assert prof.json()["data"]["upi_id"] == "priya@okicici"

    # 3. Normal creator is blocked from admin panel & integration status endpoints
    assert (await client.get("/api/v1/admin/overview", headers=creator_headers)).status_code == 403
    assert (await client.get("/api/v1/admin/users", headers=creator_headers)).status_code == 403
    assert (await client.get("/api/v1/integrations/whatsapp/status", headers=creator_headers)).status_code == 403

    # 4. Admin can fetch overview, users, collaborations, and trigger global scan
    overview = await client.get("/api/v1/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json()["data"]["metrics"]["total_users"] == 2
    assert "system" in overview.json()["data"]

    users_list = await client.get("/api/v1/admin/users", headers=admin_headers)
    assert users_list.status_code == 200
    assert len(users_list.json()["data"]) == 2

    scan_all = await client.post("/api/v1/admin/scan-all", headers=admin_headers)
    assert scan_all.status_code == 200

    # 5. Admin disables creator -> creator gets 403 ACCOUNT_DISABLED on /me and login
    disable = await client.patch(
        f"/api/v1/admin/users/{creator_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert disable.status_code == 200
    assert disable.json()["data"]["is_active"] is False

    blocked_me = await client.get("/api/v1/auth/me", headers=creator_headers)
    assert blocked_me.status_code == 403
    assert blocked_me.json()["error_code"] == "ACCOUNT_DISABLED"

    blocked_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "creator1@gmail.com", "password": "Creator@2026"},
    )
    assert blocked_login.status_code == 403
    assert blocked_login.json()["error_code"] == "ACCOUNT_DISABLED"

    # 6. Admin cannot disable themselves
    self_id = admin_reg.json()["data"]["user"]["id"]
    self_disable = await client.patch(
        f"/api/v1/admin/users/{self_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert self_disable.status_code == 400
