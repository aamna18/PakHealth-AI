from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.core import auth


class FakeSupabaseQuery:
    def __init__(self, rows):
        self.rows = rows

    def select(self, *args):
        return self

    def eq(self, *args):
        return self

    def limit(self, *args):
        return self

    def execute(self):
        return SimpleNamespace(data=self.rows)


class FakeSupabase:
    def __init__(self, rows):
        self.rows = rows

    def table(self, name):
        assert name == "profiles"
        return FakeSupabaseQuery(self.rows)


def credentials():
    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="synthetic-test-token",
    )


def test_missing_authentication_token():
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(None)

    assert exc.value.status_code == 401


def test_invalid_authentication_token(monkeypatch):
    monkeypatch.setattr(
        auth.httpx,
        "get",
        lambda *args, **kwargs: SimpleNamespace(status_code=401),
    )

    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials())

    assert exc.value.status_code == 401


def test_authentication_service_unavailable(monkeypatch):
    def raise_connection_error(*args, **kwargs):
        raise httpx.ConnectError("Synthetic network failure")

    monkeypatch.setattr(auth.httpx, "get", raise_connection_error)

    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials())

    assert exc.value.status_code == 503


def test_valid_token_returns_database_profile(monkeypatch):
    profile = {
        "id": "synthetic-profile-001",
        "full_name": "Synthetic Patient",
        "role": "patient",
    }

    monkeypatch.setattr(
        auth.httpx,
        "get",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=200,
            json=lambda: {"id": "synthetic-profile-001"},
        ),
    )

    monkeypatch.setattr(
        auth,
        "supabase_admin",
        FakeSupabase([profile]),
    )

    result = auth.get_current_user(credentials())

    assert result == profile
    assert result["role"] == "patient"


def test_missing_application_profile(monkeypatch):
    monkeypatch.setattr(
        auth.httpx,
        "get",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=200,
            json=lambda: {"id": "synthetic-profile-002"},
        ),
    )

    monkeypatch.setattr(
        auth,
        "supabase_admin",
        FakeSupabase([]),
    )

    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials())

    assert exc.value.status_code == 403
