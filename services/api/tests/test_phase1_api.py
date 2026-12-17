"""Phase 1 integration tests using moto DynamoDB and FastAPI TestClient."""

import os
from typing import Generator

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import get_settings
from app.main import app


@pytest.fixture()
def client(monkeypatch) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("DYNAMODB_TABLE_NAME", "saathi-test-core")
    monkeypatch.delenv("DYNAMODB_ENDPOINT_URL", raising=False)
    monkeypatch.delenv("COGNITO_USER_POOL_ID", raising=False)
    monkeypatch.setenv("AUTH_MODE", "dev")
    get_settings.cache_clear()

    with mock_aws():
        ddb = boto3.client("dynamodb", region_name="ap-south-1")
        ddb.create_table(
            TableName="saathi-test-core",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
                {"AttributeName": "GSI1PK", "AttributeType": "S"},
                {"AttributeName": "GSI1SK", "AttributeType": "S"},
            ],
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )
        with TestClient(app) as test_client:
            yield test_client

    get_settings.cache_clear()


def _register_and_headers(
    client: TestClient, email: str, name: str, role: str = "FAMILY"
) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/dev/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "name": name,
            "role": role,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_access_rejected(client: TestClient) -> None:
    resp = client.get("/api/v1/profiles")
    assert resp.status_code == 401


def test_auth_register_login_and_me(client: TestClient) -> None:
    headers = _register_and_headers(client, "family1@example.com", "Asha Sharma")
    me_resp = client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "family1@example.com"
    assert me_resp.json()["role"] == "FAMILY"

    login_resp = client.post(
        "/api/v1/auth/dev/login",
        json={"email": "family1@example.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


def test_elderly_profile_crud_and_ownership_isolation(client: TestClient) -> None:
    family_a = _register_and_headers(client, "famA@example.com", "Family A")
    family_b = _register_and_headers(client, "famB@example.com", "Family B")
    admin_headers = _register_and_headers(
        client, "admin@example.com", "Platform Admin", role="ADMIN"
    )

    # Create profile as Family A
    create_resp = client.post(
        "/api/v1/profiles",
        headers=family_a,
        json={
            "name": "Ramesh Gupta",
            "preferred_language": "hi",
            "timezone": "Asia/Kolkata",
            "location": "Jaipur",
            "consent_status": "granted",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    profile = create_resp.json()
    profile_id = profile["profile_id"]
    assert profile["status"] == "active"
    assert profile["consent_status"] == "granted"
    assert profile["is_demo"] is False

    # Family B cannot view, update, or deactivate Family A's profile
    assert client.get(f"/api/v1/profiles/{profile_id}", headers=family_b).status_code == 403
    assert (
        client.patch(
            f"/api/v1/profiles/{profile_id}",
            headers=family_b,
            json={"location": "Hack"},
        ).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/profiles/{profile_id}/deactivate", headers=family_b).status_code
        == 403
    )

    # Family B cannot list all profiles
    assert client.get("/api/v1/profiles?include_all=true", headers=family_b).status_code == 403

    # ADMIN can view Family A's profile and list all profiles
    assert client.get(f"/api/v1/profiles/{profile_id}", headers=admin_headers).status_code == 200
    all_resp = client.get("/api/v1/profiles?include_all=true", headers=admin_headers)
    assert all_resp.status_code == 200
    assert all_resp.json()["count"] == 1

    # Family A edits and deactivates profile
    patch_resp = client.patch(
        f"/api/v1/profiles/{profile_id}",
        headers=family_a,
        json={"location": "Malviya Nagar, Jaipur"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["location"] == "Malviya Nagar, Jaipur"

    deact_resp = client.post(f"/api/v1/profiles/{profile_id}/deactivate", headers=family_a)
    assert deact_resp.status_code == 200
    assert deact_resp.json()["status"] == "inactive"


def test_emergency_contacts_validation_and_reorder(client: TestClient) -> None:
    headers = _register_and_headers(client, "contacts@example.com", "Caregiver")
    p_resp = client.post(
        "/api/v1/profiles",
        headers=headers,
        json={"name": "Savitri Devi", "preferred_language": "hi"},
    )
    profile_id = p_resp.json()["profile_id"]

    # Invalid Indian phone number rejected
    bad_phone = client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Invalid",
            "phone_number": "12345",
            "relationship": "Son",
            "priority": 1,
            "designation": "primary",
        },
    )
    assert bad_phone.status_code == 422

    # Valid Indian phone numbers normalized to +91XXXXXXXXXX
    c1 = client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Vikram",
            "phone_number": "9876543210",
            "relationship": "Son",
            "priority": 1,
            "designation": "primary",
            "consent_status": "granted",
        },
    ).json()
    assert c1["phone_number"] == "+919876543210"

    c2 = client.post(
        f"/api/v1/profiles/{profile_id}/contacts",
        headers=headers,
        json={
            "name": "Neha",
            "phone_number": "+91 98111-22233",
            "relationship": "Daughter",
            "priority": 2,
            "designation": "secondary",
            "consent_status": "granted",
        },
    ).json()
    assert c2["phone_number"] == "+919811122233"

    # Reorder: Neha first, Vikram second
    reorder_resp = client.put(
        f"/api/v1/profiles/{profile_id}/contacts/reorder",
        headers=headers,
        json={"contact_ids": [c2["contact_id"], c1["contact_id"]]},
    )
    assert reorder_resp.status_code == 200
    reordered = reorder_resp.json()
    assert reordered[0]["contact_id"] == c2["contact_id"]
    assert reordered[0]["priority"] == 1
    assert reordered[0]["designation"] == "primary"
    assert reordered[1]["contact_id"] == c1["contact_id"]
    assert reordered[1]["priority"] == 2
    assert reordered[1]["designation"] == "secondary"


def test_checkin_settings_and_dashboard_summary(client: TestClient) -> None:
    headers = _register_and_headers(client, "dash@example.com", "Family Dash")
    p_resp = client.post(
        "/api/v1/profiles",
        headers=headers,
        json={
            "name": "Mohan Lal",
            "preferred_language": "hi",
            "timezone": "Asia/Kolkata",
            "consent_status": "granted",
        },
    )
    profile_id = p_resp.json()["profile_id"]

    # Configure check-in settings
    put_resp = client.put(
        f"/api/v1/profiles/{profile_id}/checkin-settings",
        headers=headers,
        json={
            "preferred_times": ["09:00", "20:30"],
            "days_of_week": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
            "language": "hi",
            "enabled": True,
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["enabled"] is True

    # Dashboard summary reflects persisted profile, check-ins, and activity
    dash_resp = client.get("/api/v1/dashboard/summary", headers=headers)
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert dash["metrics"]["people_monitored"] == 1
    assert dash["metrics"]["todays_checkins"] == 2
    assert dash["metrics"]["active_emergency_incidents"] == 0
    assert len(dash["profile_cards"]) == 1
    assert len(dash["upcoming_checkins"]) == 2
    assert len(dash["recent_activity"]) >= 2


def test_profiles_pagination(client: TestClient) -> None:
    headers = _register_and_headers(client, "page@example.com", "Paginator")
    for idx in range(3):
        resp = client.post(
            "/api/v1/profiles",
            headers=headers,
            json={"name": f"Elder {idx}", "preferred_language": "en"},
        )
        assert resp.status_code == 201

    page1 = client.get("/api/v1/profiles?limit=2", headers=headers).json()
    assert page1["count"] == 2
    assert page1["next_cursor"] is not None

    page2 = client.get(
        f"/api/v1/profiles?limit=2&cursor={page1['next_cursor']}",
        headers=headers,
    ).json()
    assert page2["count"] == 1
    assert page2["next_cursor"] is None
