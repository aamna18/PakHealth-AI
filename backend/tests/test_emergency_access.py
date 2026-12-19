import hashlib
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import healthcare
from app.core.auth import get_current_user


class FakeSupabase:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def rpc(self, function_name, parameters):
        self.calls.append((function_name, parameters))
        return SimpleNamespace(
            execute=lambda: SimpleNamespace(data=self.result)
        )

    def table(self, table_name):
        return FakeQuery()


class FakeQuery:
    def select(self, *args):
        return self

    def eq(self, *args):
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, *args):
        return self


def make_client(monkeypatch, rpc_result):
    fake_supabase = FakeSupabase(rpc_result)
    monkeypatch.setattr(healthcare, "supabase_admin", fake_supabase)
    monkeypatch.setattr(
        healthcare,
        "get_patient",
        lambda patient_id: {
            "profile_id": "synthetic-patient-profile",
            "blood_group": "O+",
            "date_of_birth": "2000-01-01",
        },
    )
    monkeypatch.setattr(healthcare, "_profile_name", lambda profile_id: "Synthetic Patient")
    monkeypatch.setattr(healthcare, "select_many", lambda query, message: [])
    monkeypatch.setattr(healthcare, "write_audit_log", lambda **kwargs: None)

    app = FastAPI()
    app.include_router(healthcare.router)
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "synthetic-doctor-profile",
        "role": "doctor",
    }

    return TestClient(app), fake_supabase


def test_emergency_access_uses_atomic_token_consumption(monkeypatch):
    client, fake_supabase = make_client(
        monkeypatch,
        [{"token_id": "synthetic-token-id", "patient_id": "synthetic-patient-id"}],
    )
    raw_token = "synthetic-emergency-token-value"

    response = client.post("/api/emergency/access", json={"token": raw_token})

    assert response.status_code == 200
    assert response.json()["token_consumed"] is True
    assert fake_supabase.calls == [
        (
            "consume_emergency_token",
            {"p_token_hash": hashlib.sha256(raw_token.encode("utf-8")).hexdigest()},
        )
    ]


def test_emergency_access_rejects_consumed_or_expired_token(monkeypatch):
    client, _ = make_client(monkeypatch, [])

    response = client.post(
        "/api/emergency/access",
        json={"token": "synthetic-emergency-token-value"},
    )

    assert response.status_code == 403
