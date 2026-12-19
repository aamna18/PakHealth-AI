import pytest
from pydantic import ValidationError

from app.schemas.ai_review import MedicalReportReview
from app.services.ai.record_mapper import build_draft_payload
from app.services.ai.alert_service import detect_synthetic_alerts


def sample_extraction():
    return {
        "document_type": "lab_report",
        "full_text": "Synthetic laboratory report",
        "patient_name": "Alex Example",
        "report_date": "2026-12-19",
        "facility_name": "Sample Laboratory",
        "lab_results": [
            {
                "test_name": "Haemoglobin",
                "result": "14.2",
                "unit": "g/dL",
                "reference_range": None,
                "reported_flag": None,
                "source_text": "Haemoglobin: 14.2 g/dL",
            },
            {
                "test_name": "Urine Protein",
                "result": "Trace",
                "unit": None,
                "reference_range": None,
                "reported_flag": None,
                "source_text": "Urine Protein: Trace",
            },
        ],
        "medications": [],
        "other_fields": [],
        "uncertain_items": [],
    }


def test_lab_report_mapping():
    result = build_draft_payload(sample_extraction())

    assert result["medical_record"]["source_type"] == "lab_scan"
    assert result["medical_record"]["history_layer"] == "specific"
    assert result["medical_record"]["record_data"]["review_status"] == "draft"
    assert result["saved_to_database"] is False
    assert len(result["lab_results"]) == 2


def test_numeric_result_mapping():
    result = build_draft_payload(sample_extraction())

    haemoglobin = result["lab_results"][0]

    assert haemoglobin["value_numeric"] == "14.2"
    assert haemoglobin["value_text"] is None
    assert haemoglobin["unit"] == "g/dL"


def test_text_result_mapping():
    result = build_draft_payload(sample_extraction())

    urine_protein = result["lab_results"][1]

    assert urine_protein["value_numeric"] is None
    assert urine_protein["value_text"] == "Trace"


def test_prescription_mapping():
    extraction = sample_extraction()
    extraction["document_type"] = "prescription"
    extraction["medications"] = [
        {
            "name": "Synthetic Medicine",
            "strength": "10 mg",
            "dosage": "1 tablet",
            "route": "oral",
            "frequency": "once daily",
            "duration": "5 days",
        }
    ]

    result = build_draft_payload(extraction)

    assert result["medical_record"]["source_type"] == "prescription_scan"
    assert len(result["medications_for_review"]) == 1


def test_abnormal_alert_detection():
    observations = [
        {
            "record_id": "R001",
            "test_name": "Test Low",
            "numeric_value": 3.0,
            "unit": "unit",
            "reference_low": 5.0,
            "reference_high": 10.0,
        },
        {
            "record_id": "R002",
            "test_name": "Test High",
            "numeric_value": 15.0,
            "unit": "unit",
            "reference_low": 5.0,
            "reference_high": 10.0,
        },
        {
            "record_id": "R003",
            "test_name": "Flagged Test",
            "numeric_value": 7.0,
            "reported_flag": "H",
        },
        {
            "record_id": "R004",
            "test_name": "Normal Test",
            "numeric_value": 7.0,
            "reference_low": 5.0,
            "reference_high": 10.0,
        },
    ]

    result = detect_synthetic_alerts(observations)

    assert len(result["alerts"]) == 3
    assert result["records_reviewed"] == 4
    assert result["records_without_alert"] == 1


def test_reference_range_boundaries():
    observations = [
        {
            "record_id": "R001",
            "test_name": "Lower Boundary",
            "numeric_value": 5.0,
            "reference_low": 5.0,
            "reference_high": 10.0,
        },
        {
            "record_id": "R002",
            "test_name": "Upper Boundary",
            "numeric_value": 10.0,
            "reference_low": 5.0,
            "reference_high": 10.0,
        },
    ]

    result = detect_synthetic_alerts(observations)

    assert result["alerts"] == []
    assert result["records_without_alert"] == 2


def test_invalid_reference_range():
    observations = [
        {
            "record_id": "R001",
            "test_name": "Invalid Test",
            "numeric_value": 7.0,
            "reference_low": 12.0,
            "reference_high": 5.0,
        }
    ]

    with pytest.raises(ValidationError):
        detect_synthetic_alerts(observations)


def test_patient_review_requires_confirmation():
    review = {
        "document_type": "lab_report",
        "patient_confirmed": False,
    }

    with pytest.raises(ValidationError):
        MedicalReportReview.model_validate(review)


def test_confirmed_patient_review():
    review = {
        "draft_id": "00000000-0000-4000-8000-000000000001",
        "document_type": "lab_report",
        "patient_confirmed": True,
    }

    result = MedicalReportReview.model_validate(review)

    assert result.patient_confirmed is True
from app.services.ai.record_mapper import _parse_report_date


def test_report_date_is_preserved():
    result = _parse_report_date("19 December 2026")
    assert result == "2026-12-19T00:00:00+00:00"


def test_invalid_report_date_returns_none():
    result = _parse_report_date("Unclear date")
    assert result is None

from app.services.ai.input_validation import validate_synthetic_records


def test_valid_synthetic_records():
    records = [{"record_id": "R001", "title": "Sample"}]
    assert validate_synthetic_records(records) == {"R001"}


def test_duplicate_record_ids_rejected():
    records = [
        {"record_id": "R001"},
        {"record_id": "R001"},
    ]

    with pytest.raises(ValueError, match="Duplicate"):
        validate_synthetic_records(records)


def test_more_than_50_records_rejected():
    records = [
        {"record_id": f"R{i:03d}"}
        for i in range(51)
    ]

    with pytest.raises(ValueError, match="50 records"):
        validate_synthetic_records(records)


def test_payload_over_100kb_rejected():
    records = [
        {
            "record_id": "R001",
            "details": {"text": "x" * 100001},
        }
    ]

    with pytest.raises(ValueError, match="100 KB"):
        validate_synthetic_records(records)


def test_invalid_json_data_rejected():
    records = [
        {
            "record_id": "R001",
            "value": float("nan"),
        }
    ]

    with pytest.raises(ValueError, match="valid JSON"):
        validate_synthetic_records(records)
