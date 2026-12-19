from types import SimpleNamespace

from app.schemas.ai_review import MedicalReportReview
from app.services.ai import report_persistence_service as persistence


def test_confirmed_report_preserves_iso_report_date(monkeypatch):
    captured = {}

    monkeypatch.setattr(
        persistence,
        "ensure_demo_patient",
        lambda user: ("synthetic-profile-001", "synthetic-patient-001"),
    )

    class FakeQuery:
        def execute(self):
            return SimpleNamespace(data={"status": "saved"})

    def fake_rpc(function_name, arguments):
        captured["function_name"] = function_name
        captured["arguments"] = arguments
        return FakeQuery()

    monkeypatch.setattr(
        persistence.supabase_admin,
        "rpc",
        fake_rpc,
    )

    review = MedicalReportReview(
        draft_id="00000000-0000-4000-8000-000000000001",
        document_type="lab_report",
        report_date="19 December 2026",
        patient_confirmed=True,
    )

    result = persistence.save_confirmed_demo_report(
        review,
        {"id": "synthetic-profile-001", "role": "patient"},
    )

    assert result["status"] == "saved"
    assert captured["function_name"] == "confirm_ai_demo_report"
    assert (
        captured["arguments"]["p_record"]["record_date"]
        == "2026-12-19T00:00:00+00:00"
    )
