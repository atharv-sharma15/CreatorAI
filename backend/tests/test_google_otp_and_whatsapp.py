from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import AsyncClient

from app.core.config import get_settings
from app.integrations.google_auth import GoogleUserInfo
from app.integrations.whatsapp_client import WhatsAppClient, build_wa_me_url, normalize_e164_phone


@pytest.mark.asyncio
async def test_google_auth_with_valid_otp_verification(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DEV_MOCK_PROVIDERS", "true")
    monkeypatch.setenv("OTP_REQUIRED_ON_GOOGLE_LOGIN", "true")
    get_settings.cache_clear()

    # 1. Google Sign-In with a verified Google token (mocking Google tokeninfo verifier)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    get_settings.cache_clear()

    fake_google_user = GoogleUserInfo(
        sub="google-sub-12345",
        email="creator.google@gmail.com",
        name="Aarav Mehta",
        avatar_url="https://example.com/avatar.png",
        email_verified=True,
    )

    with patch(
        "app.integrations.google_auth.GoogleAuthVerifier.verify_id_token",
        new=AsyncMock(return_value=fake_google_user),
    ):
        resp = await client.post("/api/v1/auth/google", json={"id_token": "fake.jwt.google.token"})

    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["otp_required"] is True
    assert data["delivery_channel"] == "EMAIL"
    assert len(data["dev_otp"]) == 6
    challenge_id = data["challenge_id"]
    valid_otp = data["dev_otp"]

    # 2. Wrong OTP fails with 401 INVALID_OTP
    wrong_otp = "000000" if valid_otp != "000000" else "999999"
    bad_verify = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge_id, "otp": wrong_otp},
    )
    assert bad_verify.status_code == 401
    assert bad_verify.json()["error_code"] == "INVALID_OTP"

    # 3. Valid OTP issues JWT and marks user email_verified
    ok_verify = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge_id, "otp": valid_otp},
    )
    assert ok_verify.status_code == 200, ok_verify.text
    auth_data = ok_verify.json()["data"]
    assert auth_data["access_token"]
    assert auth_data["user"]["email"] == "creator.google@gmail.com"
    assert auth_data["user"]["auth_provider"] == "google"
    assert auth_data["user"]["email_verified"] is True

    # 4. Challenge is single-use; reusing fails
    replay = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge_id, "otp": valid_otp},
    )
    assert replay.status_code == 400
    assert replay.json()["error_code"] == "OTP_EXPIRED"


@pytest.mark.asyncio
async def test_email_otp_max_attempts_and_whatsapp_otp(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DEV_MOCK_PROVIDERS", "true")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    get_settings.cache_clear()

    # Request OTP via WhatsApp channel
    req_resp = await client.post(
        "/api/v1/auth/otp/request",
        json={"email": "wauser@gmail.com", "channel": "WHATSAPP", "phone": "+919876543210"},
    )
    assert req_resp.status_code == 200, req_resp.text
    challenge_id = req_resp.json()["data"]["challenge_id"]
    valid_otp = req_resp.json()["data"]["dev_otp"]

    # Immediate resend hits 30s cooldown -> 429 OTP_RESEND_COOLDOWN
    resend_resp = await client.post("/api/v1/auth/otp/resend", json={"challenge_id": challenge_id})
    assert resend_resp.status_code == 429
    assert resend_resp.json()["error_code"] == "OTP_RESEND_COOLDOWN"

    # Exhaust 5 invalid attempts -> 429 OTP_MAX_ATTEMPTS
    wrong_otp = "111111" if valid_otp != "111111" else "222222"
    for i in range(5):
        attempt = await client.post(
            "/api/v1/auth/otp/verify",
            json={"challenge_id": challenge_id, "otp": wrong_otp},
        )
        if i < 4:
            assert attempt.status_code == 401
        else:
            assert attempt.status_code == 429
            assert attempt.json()["error_code"] == "OTP_MAX_ATTEMPTS"


@pytest.mark.asyncio
async def test_whatsapp_meta_and_twilio_and_endpoints(client: AsyncClient, monkeypatch):
    # Phone normalization & wa.me helper
    assert normalize_e164_phone("9876543210") == "+919876543210"
    assert normalize_e164_phone("whatsapp:+91 98765-43210") == "+919876543210"
    assert build_wa_me_url("+919876543210", "Hi Rahul") == "https://wa.me/919876543210?text=Hi%20Rahul"

    # Meta WhatsApp Cloud API request verification
    monkeypatch.setenv("WHATSAPP_PROVIDER", "meta")
    monkeypatch.setenv("META_WHATSAPP_TOKEN", "meta-test-token")
    monkeypatch.setenv("META_WHATSAPP_PHONE_NUMBER_ID", "1234567890")
    get_settings.cache_clear()

    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = request.read().decode("utf-8")
        return httpx.Response(200, json={"messages": [{"id": "wamid.HBgMOTE5ODc2NTQzMjEw"}]})

    transport = httpx.MockTransport(handler)
    orig_async_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_async_client(*args, **kwargs)

    with patch("app.integrations.whatsapp_client.httpx.AsyncClient", side_effect=patched_client):
        wa = WhatsAppClient()
        res = await wa.send_whatsapp_detailed("+919876543210", "Payment reminder test")

    assert res.delivery_mode == "META"
    assert res.provider_message_id == "wamid.HBgMOTE5ODc2NTQzMjEw"
    assert "graph.facebook.com" in str(captured["url"])
    assert captured["auth"] == "Bearer meta-test-token"

    # Reset back to dev mock mode for admin API endpoint test
    monkeypatch.setenv("WHATSAPP_PROVIDER", "auto")
    monkeypatch.setenv("META_WHATSAPP_TOKEN", "")
    monkeypatch.setenv("META_WHATSAPP_PHONE_NUMBER_ID", "")
    monkeypatch.setenv("DEV_MOCK_PROVIDERS", "true")
    monkeypatch.setenv("ADMIN_EMAILS", "waapi@gmail.com")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Priya", "email": "waapi@gmail.com", "password": "Creator@2026"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['data']['access_token']}"}

    status_resp = await client.get("/api/v1/integrations/whatsapp/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["data"]["active_provider"] == "mock"

    test_resp = await client.post(
        "/api/v1/integrations/whatsapp/test",
        headers=headers,
        json={"to_phone": "+919876543210", "message": "Hello from CreatorPay AI"},
    )
    assert test_resp.status_code == 200
    assert test_resp.json()["data"]["delivery_mode"] == "MOCK"
    assert test_resp.json()["data"]["wa_me_url"].startswith("https://wa.me/919876543210")
