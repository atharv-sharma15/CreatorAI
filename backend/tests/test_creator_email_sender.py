from datetime import timedelta
from urllib.parse import parse_qs, urlparse
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.core.config import get_settings
from app.core.security import decrypt_secret, encrypt_secret
from app.integrations.google_auth import GoogleUserInfo
from app.services.status_rules import today_ist


@pytest.mark.asyncio
async def test_creator_email_sender_reply_to_and_personal_smtp_and_gmail(client: AsyncClient, monkeypatch):
    # 1. Encryption roundtrip
    cipher = encrypt_secret("my-super-secret-refresh-token")
    assert cipher != "my-super-secret-refresh-token"
    assert decrypt_secret(cipher) == "my-super-secret-refresh-token"

    # 2. Register creator & create overdue deal + email draft
    reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Priya Sharma", "email": "priya.sender@gmail.com", "password": "Creator@2026"},
    )
    assert reg.status_code == 201
    assert reg.json()["data"]["user"]["email_sender_mode"] == "platform_reply_to"
    headers = {"Authorization": f"Bearer {reg.json()['data']['access_token']}"}

    c_resp = await client.post(
        "/api/v1/collaborations",
        headers=headers,
        json={
            "brand_name": "Boat",
            "contact_person": "Rahul",
            "contact_email": "rahul@boat.com",
            "amount": 50000,
            "due_date": (today_ist() - timedelta(days=2)).isoformat(),
        },
    )
    collab_id = c_resp.json()["data"]["id"]

    # 3. Connect personal SMTP (mocking SMTP login verification)
    with patch(
        "app.integrations.email_client.EmailClient.verify_smtp_credentials",
        new=AsyncMock(return_value=None),
    ):
        conn = await client.put(
            "/api/v1/auth/email-sender",
            headers=headers,
            json={
                "smtp_host": "smtp.gmail.com",
                "smtp_port": 587,
                "smtp_user": "priya.sender@gmail.com",
                "smtp_password": "abcd efgh ijkl mnop",
            },
        )
    assert conn.status_code == 200, conn.text
    assert conn.json()["data"]["email_sender_mode"] == "personal_smtp"
    assert conn.json()["data"]["connected_sender_email"] == "priya.sender@gmail.com"

    # 4. Generate draft and send via creator's personal SMTP
    gen = await client.post(
        "/api/v1/followups/generate",
        headers=headers,
        json={"collaboration_id": collab_id, "channel": "EMAIL"},
    )
    fid = gen.json()["data"]["id"]

    captured: dict[str, object] = {}

    async def fake_smtp_send(self, **kwargs):
        captured.update(kwargs)
        return "smtp_personal_123"

    with patch("app.integrations.email_client.EmailClient._send_via_smtp", new=fake_smtp_send):
        sent = await client.post(f"/api/v1/followups/{fid}/send-email", headers=headers)

    assert sent.status_code == 200, sent.text
    assert sent.json()["data"]["sender_mode"] == "PERSONAL_SMTP"
    assert sent.json()["data"]["sent_from"] == "priya.sender@gmail.com"
    assert captured["username"] == "priya.sender@gmail.com"
    assert captured["password"] == "abcdefghijklmnop"
    assert "priya.sender@gmail.com" in str(captured["from_header"])

    # 5. Disconnect personal SMTP -> back to platform_reply_to
    disc = await client.delete("/api/v1/auth/email-sender", headers=headers)
    assert disc.status_code == 200
    assert disc.json()["data"]["email_sender_mode"] == "platform_reply_to"

    # 6. Gmail OAuth connect URL works when GOOGLE_CLIENT_ID + GOOGLE_CLIENT_SECRET are set
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-123.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret-xyz")
    get_settings.cache_clear()

    url_resp = await client.get("/api/v1/auth/gmail/connect-url", headers=headers)
    assert url_resp.status_code == 200
    connect_url = url_resp.json()["data"]["connect_url"]
    assert "accounts.google.com/o/oauth2/v2/auth" in connect_url
    assert "gmail.send" in connect_url


@pytest.mark.asyncio
async def test_unified_google_login_auto_connects_gmail_in_one_step(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-123.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret-xyz")
    monkeypatch.setenv("OTP_REQUIRED_ON_GOOGLE_LOGIN", "false")
    get_settings.cache_clear()

    # 1. Providers endpoint advertises unified 1-step OAuth
    prov = await client.get("/api/v1/auth/providers")
    assert prov.status_code == 200
    assert prov.json()["data"]["google_oauth_unified"] is True

    # 2. /google/start redirects to Google OAuth requesting gmail.send + profile
    start = await client.get("/api/v1/auth/google/start", follow_redirects=False)
    assert start.status_code == 307
    loc = start.headers["location"]
    assert "accounts.google.com/o/oauth2/v2/auth" in loc
    assert "gmail.send" in loc
    state = parse_qs(urlparse(loc).query)["state"][0]

    # 3. /google/callback exchanges code, auto-connects Gmail, and redirects with one-time ticket
    fake_user = GoogleUserInfo(
        sub="google-unified-sub-999",
        email="auto.gmail@gmail.com",
        name="Auto Creator",
        avatar_url=None,
        email_verified=True,
    )
    with patch(
        "app.integrations.gmail_client.GmailClient.exchange_login_code",
        new=AsyncMock(return_value=(fake_user, "1//refresh-token-abc")),
    ):
        cb = await client.get(
            "/api/v1/auth/google/callback",
            params={"state": state, "code": "fake-auth-code"},
            follow_redirects=False,
        )
    assert cb.status_code == 307
    ticket = parse_qs(urlparse(cb.headers["location"]).query)["oauth_ticket"][0]

    # 4. Frontend exchanges one-time handoff ticket -> user is logged in AND Gmail is ALREADY connected!
    handoff = await client.post("/api/v1/auth/google/handoff", json={"ticket": ticket})
    assert handoff.status_code == 200, handoff.text
    data = handoff.json()["data"]
    assert data["access_token"]
    assert data["user"]["email"] == "auto.gmail@gmail.com"
    assert data["user"]["email_sender_mode"] == "gmail_oauth"
    assert data["user"]["connected_sender_email"] == "auto.gmail@gmail.com"

    # Ticket cannot be replayed
    replay = await client.post("/api/v1/auth/google/handoff", json={"ticket": ticket})
    assert replay.status_code == 400
