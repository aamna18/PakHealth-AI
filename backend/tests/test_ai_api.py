import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.api import ai as ai_api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(ai_api.settings, "ai_demo_mode", True)

    # Keep API tests isolated from the live Supabase database.
    monkeypatch.setattr(
        ai_api,
        "ensure_demo_patient",
        lambda user: ("synthetic-profile-001", "synthetic-patient-001"),
    )
    monkeypatch.setattr(
        ai_api,
        "create_demo_report_draft",
        lambda user, extraction: {
            "id": "00000000-0000-4000-8000-000000000001",
            "expires_at": "2026-12-19T15:30:00+00:00",
        },
    )
    monkeypatch.setattr(
        ai_api,
        "save_confirmed_demo_report",
        lambda review, user: {
            "status": "saved",
            "synthetic_demo": True,
            "verification_status": "pending",
            "medical_record": {
                "id": "00000000-0000-4000-8000-000000000002"
            },
            "lab_results": [],
        },
    )

    test_app = FastAPI()
    test_app.include_router(ai_api.router)

    test_app.dependency_overrides[get_current_user] = lambda: {
        "id": "synthetic-patient-001",
        "role": "patient",
    }

    with TestClient(test_app) as test_client:
        yield test_client


def sample_extraction():
    return {
        "document_type": "lab_report",
        "full_text": "Synthetic laboratory report",
        "patient_name": "Alex Example",
        "report_date": "2026-12-19",
        "facility_name": "Sample Laboratory",
        "lab_results": [
            {
                "test_name": "Glucose",
                "result": "95",
                "unit": "mg/dL",
                "reference_range": None,
                "reported_flag": None,
                "source_text": "Glucose: 95 mg/dL",
            }
        ],
        "medications": [],
        "other_fields": [],
        "uncertain_items": [],
    }


def sample_records():
    return [
        {
            "record_id": "SYN-001",
            "record_date": "2026-12-19",
            "record_type": "lab_result",
            "title": "Synthetic Glucose Result",
            "details": {"value": "95", "unit": "mg/dL"},
        }
    ]


def test_extract_report_success(client, monkeypatch):
    monkeypatch.setattr(
        ai_api,
        "extract_synthetic_report",
        lambda file_bytes, mime_type: sample_extraction(),
    )

    response = client.post(
        "/api/ai/extract-report",
        files={
            "file": (
                "synthetic.pdf",
                b"%PDF-1.4 synthetic test content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "extracted_for_review"
    assert body["draft_saved_to_database"] is True
    assert body["medical_record_saved"] is False
    assert body["draft_id"] == "00000000-0000-4000-8000-000000000001"
    assert body["draft"]["lab_results"][0]["test_name"] == "Glucose"


def test_extract_report_rejects_invalid_content_type(client):
    response = client.post(
        "/api/ai/extract-report",
        files={
            "file": (
                "sample.txt",
                b"synthetic text",
                "text/plain",
            )
        },
    )

    assert response.status_code == 415


def test_review_report_success(client):
    response = client.post(
        "/api/ai/review-report",
        json={
            "draft_id": "00000000-0000-4000-8000-000000000001",
            "document_type": "lab_report",
            "patient_name": "Alex Example",
            "lab_results": [],
            "patient_confirmed": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["persistence_enabled"] is True
    assert response.json()["status"] == "saved_for_demo"


def test_summarize_history_success(client, monkeypatch):
    monkeypatch.setattr(
        ai_api,
        "summarize_synthetic_history",
        lambda records: {
            "overall_summary": "One synthetic laboratory record.",
            "timeline": [],
            "documented_facts": ["Glucose: 95 mg/dL"],
            "missing_or_unclear_information": [],
            "source_record_ids": ["SYN-001"],
        },
    )

    response = client.post(
        "/api/ai/summarize-history",
        json={"records": sample_records()},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "summary_generated"
    assert response.json()["saved_to_database"] is False


def test_detect_alerts_success(client, monkeypatch):
    monkeypatch.setattr(
        ai_api,
        "detect_synthetic_alerts",
        lambda observations: {
            "alerts": [],
            "records_reviewed": 1,
            "records_without_alert": 1,
            "disclaimer": "Synthetic demonstration only.",
        },
    )

    response = client.post(
        "/api/ai/detect-alerts",
        json={
            "observations": [
                {
                    "record_id": "SYN-001",
                    "test_name": "Glucose",
                    "numeric_value": 95,
                    "unit": "mg/dL",
                    "reference_low": 70,
                    "reference_high": 100,
                }
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "analysis_completed"


def test_healthcare_assistant_success(client, monkeypatch):
    monkeypatch.setattr(
        ai_api,
        "answer_synthetic_question",
        lambda question, records: {
            "answer": "The recorded glucose value is 95 mg/dL.",
            "used_record_ids": ["SYN-001"],
            "evidence": [
                {
                    "source_record_id": "SYN-001",
                    "relevant_information": "Glucose: 95 mg/dL",
                }
            ],
            "response_status": "answered",
            "disclaimer": "Synthetic demonstration only.",
        },
    )

    response = client.post(
        "/api/ai/assistant",
        json={
            "question": "What glucose value is recorded?",
            "records": sample_records(),
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "answer_generated"
    assert response.json()["saved_to_database"] is False


def test_doctor_role_rejected(client):
    client.app.dependency_overrides[get_current_user] = lambda: {
        "id": "synthetic-doctor-001",
        "role": "doctor",
    }

    response = client.post(
        "/api/ai/review-report",
        json={
            "draft_id": "00000000-0000-4000-8000-000000000001",
            "document_type": "lab_report",
            "patient_confirmed": True,
        },
    )

    assert response.status_code == 403


def test_ai_demo_mode_disabled(client, monkeypatch):
    monkeypatch.setattr(ai_api.settings, "ai_demo_mode", False)

    response = client.post(
        "/api/ai/review-report",
        json={
            "draft_id": "00000000-0000-4000-8000-000000000001",
            "document_type": "lab_report",
            "patient_confirmed": True,
        },
    )

    assert response.status_code == 503

def test_ai_endpoint_rejects_unauthenticated_request(monkeypatch):
    monkeypatch.setattr(ai_api.settings, "ai_demo_mode", True)

    test_app = FastAPI()
    test_app.include_router(ai_api.router)

    with TestClient(test_app) as test_client:
        response = test_client.post(
            "/api/ai/review-report",
            json={
                "document_type": "lab_report",
                "patient_confirmed": True,
            },
        )

    assert response.status_code == 401


def test_extract_report_rejects_mismatched_signature(client):
    response = client.post(
        "/api/ai/extract-report",
        files={
            "file": (
                "fake.pdf",
                b"This is not a PDF document",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 415


def test_extract_report_rejects_empty_file(client):
    response = client.post(
        "/api/ai/extract-report",
        files={
            "file": ("empty.pdf", b"", "application/pdf")
        },
    )

    assert response.status_code == 400


def test_extract_report_rejects_oversized_file(client):
    oversized_content = b"%PDF-" + (
        b"x" * (15 * 1024 * 1024)
    )

    response = client.post(
        "/api/ai/extract-report",
        files={
            "file": (
                "oversized.pdf",
                oversized_content,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 413
