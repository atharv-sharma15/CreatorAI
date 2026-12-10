from datetime import timedelta

import pytest
from httpx import AsyncClient

from app.services.status_rules import today_ist


async def register_and_headers(client: AsyncClient, email: str, name: str = "Priya Sharma") -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "Creator@2026"},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_full_creatorpay_workflow(client: AsyncClient):
    # 1. Register & login & /me
    headers = await register_and_headers(client, "priya@gmail.com")

    dup = await client.post(
        "/api/v1/auth/register",
        json={"name": "Priya", "email": "priya@gmail.com", "password": "Creator@2026"},
    )
    assert dup.status_code == 409
    assert dup.json()["error_code"] == "EMAIL_ALREADY_EXISTS"

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "priya@gmail.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error_code"] == "INVALID_CREDENTIALS"

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "priya@gmail.com"

    # 2. Create an overdue collaboration & an active collaboration
    today = today_ist()
    overdue_due = (today - timedelta(days=5)).isoformat()
    future_due = (today + timedelta(days=20)).isoformat()

    c1_resp = await client.post(
        "/api/v1/collaborations",
        headers=headers,
        json={
            "brand_name": "Boat",
            "agency_name": "Chtrbox",
            "contact_person": "Rahul Sharma",
            "contact_email": "rahul@gmail.com",
            "contact_phone": "+919999999999",
            "amount": 50000,
            "due_date": overdue_due,
        },
    )
    assert c1_resp.status_code == 201
    c1 = c1_resp.json()["data"]
    assert c1["status"] == "OVERDUE"
    assert c1["overdue_days"] == 5
    collab_id = c1["id"]

    c2_resp = await client.post(
        "/api/v1/collaborations",
        headers=headers,
        json={
            "brand_name": "Nykaa",
            "contact_person": "Ananya",
            "contact_email": "ananya@nykaa.com",
            "amount": 30000,
            "due_date": future_due,
        },
    )
    assert c2_resp.status_code == 201
    assert c2_resp.json()["data"]["status"] == "ACTIVE"

    # 3. Ownership check from another user -> 403 FORBIDDEN
    other_headers = await register_and_headers(client, "other@gmail.com", name="Other Creator")
    forbidden = await client.get(f"/api/v1/collaborations/{collab_id}", headers=other_headers)
    assert forbidden.status_code == 403
    assert forbidden.json()["error_code"] == "FORBIDDEN"

    # 4. Dashboard invariant check
    dash = await client.get("/api/v1/dashboard", headers=headers)
    assert dash.status_code == 200
    d = dash.json()["data"]
    assert d == {
        "total_revenue": 80000,
        "pending_amount": 30000,
        "overdue_amount": 50000,
        "paid_amount": 0,
    }
    assert d["total_revenue"] == d["paid_amount"] + d["pending_amount"] + d["overdue_amount"]

    # 5. Cannot set PAID directly via PUT
    bad_status = await client.put(
        f"/api/v1/collaborations/{collab_id}",
        headers=headers,
        json={"status": "PAID"},
    )
    assert bad_status.status_code == 422
    assert bad_status.json()["error_code"] == "INVALID_STATUS_TRANSITION"

    # 6. Generate AI follow-up draft (falls back cleanly to template without API key)
    gen = await client.post(
        "/api/v1/followups/generate",
        headers=headers,
        json={"collaboration_id": collab_id, "channel": "EMAIL"},
    )
    assert gen.status_code == 201
    f_data = gen.json()["data"]
    assert f_data["tier"] == "FIRM"  # 5 days overdue -> FIRM
    assert f_data["status"] == "DRAFT"
    assert f_data["fallback_used"] is True
    followup_id = f_data["id"]

    # Duplicate live draft blocked -> 409 DUPLICATE_FOLLOWUP
    dup_gen = await client.post(
        "/api/v1/followups/generate",
        headers=headers,
        json={"collaboration_id": collab_id, "channel": "EMAIL", "tier": "FIRM"},
    )
    assert dup_gen.status_code == 409
    assert dup_gen.json()["error_code"] == "DUPLICATE_FOLLOWUP"

    # Edit draft
    edit = await client.put(
        f"/api/v1/followups/{followup_id}",
        headers=headers,
        json={"subject": "Reminder: Boat payment", "edited_message": "Hi Rahul, quick follow-up on 50,000."},
    )
    assert edit.status_code == 200
    assert edit.json()["data"]["edited_message"] == "Hi Rahul, quick follow-up on 50,000."

    # Regenerate draft clears edited_message and refreshes generated_message
    regen = await client.post(f"/api/v1/followups/{followup_id}/regenerate", headers=headers)
    assert regen.status_code == 200
    assert regen.json()["data"]["edited_message"] is None
    assert regen.json()["data"]["status"] == "DRAFT"

    # Run user-scoped AI scan -> creates WHATSAPP draft for Boat (EMAIL already live)
    scan = await client.post("/api/v1/followups/scan", headers=headers)
    assert scan.status_code == 200
    assert scan.json()["data"]["drafts_created"] == 1

    # Regular creators cannot access admin-only integration status
    ai_status = await client.get("/api/v1/integrations/ai/status", headers=headers)
    assert ai_status.status_code == 403
    assert ai_status.json()["error_code"] == "FORBIDDEN"

    # Channel mismatch check
    wrong_chan = await client.post(f"/api/v1/followups/{followup_id}/send-whatsapp", headers=headers)
    assert wrong_chan.status_code == 422
    assert wrong_chan.json()["error_code"] == "FOLLOWUP_CHANNEL_MISMATCH"

    # Send email with Idempotency-Key
    send_headers = {**headers, "Idempotency-Key": "idem-send-001"}
    sent = await client.post(f"/api/v1/followups/{followup_id}/send-email", headers=send_headers)
    assert sent.status_code == 200
    assert sent.json()["data"]["status"] == "SENT"

    # Retrying with same Idempotency-Key returns same result
    retry = await client.post(f"/api/v1/followups/{followup_id}/send-email", headers=send_headers)
    assert retry.status_code == 200
    assert retry.json()["data"]["provider_message_id"] == sent.json()["data"]["provider_message_id"]

    # Sending again without idempotency key -> 409 FOLLOWUP_ALREADY_SENT
    resend = await client.post(f"/api/v1/followups/{followup_id}/send-email", headers=headers)
    assert resend.status_code == 409
    assert resend.json()["error_code"] == "FOLLOWUP_ALREADY_SENT"

    # 7. Partial payment + overpayment rejection + full payment + reversal
    p1 = await client.post(
        f"/api/v1/collaborations/{collab_id}/payments",
        headers=headers,
        json={"amount": 30000, "paid_date": today.isoformat(), "reference": "UTR889900112"},
    )
    assert p1.status_code == 201
    assert p1.json()["data"]["collaboration"]["balance"] == 20000
    assert p1.json()["data"]["collaboration"]["status"] == "OVERDUE"
    payment_id = p1.json()["data"]["payment"]["id"]

    over = await client.post(
        f"/api/v1/collaborations/{collab_id}/payments",
        headers=headers,
        json={"amount": 25000},
    )
    assert over.status_code == 409
    assert over.json()["error_code"] == "PAYMENT_EXCEEDS_BALANCE"

    p2 = await client.post(
        f"/api/v1/collaborations/{collab_id}/payments",
        headers=headers,
        json={"amount": 20000, "reference": "UTR889900113"},
    )
    assert p2.status_code == 201
    assert p2.json()["data"]["collaboration"]["balance"] == 0
    assert p2.json()["data"]["collaboration"]["status"] == "PAID"

    # Dashboard after Boat is PAID
    dash2 = (await client.get("/api/v1/dashboard", headers=headers)).json()["data"]
    assert dash2 == {
        "total_revenue": 80000,
        "pending_amount": 30000,
        "overdue_amount": 0,
        "paid_amount": 50000,
    }

    # Reverse first payment -> status goes back to OVERDUE
    rev = await client.delete(f"/api/v1/payments/{payment_id}", headers=headers)
    assert rev.status_code == 200
    assert rev.json()["data"]["status"] == "REVERSED"
    assert rev.json()["data"]["collaboration_status"] == "OVERDUE"

    # Soft delete collaboration
    deleted = await client.delete(f"/api/v1/collaborations/{collab_id}", headers=headers)
    assert deleted.status_code == 200
    missing = await client.get(f"/api/v1/collaborations/{collab_id}", headers=headers)
    assert missing.status_code == 404
    assert missing.json()["error_code"] == "COLLAB_NOT_FOUND"
