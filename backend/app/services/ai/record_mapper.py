from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from app.schemas.ai import MedicalReportExtraction


def _parse_report_date(value: str | None) -> str | None:
    """Parse an unambiguous report date into UTC ISO format."""

    if not value:
        return None

    value = value.strip()

    formats = (
        "%d %B %Y",
        "%d %b %Y",
        "%B %d, %Y",
        "%b %d, %Y",
        "%Y-%m-%d",
        "%Y/%m/%d",
    )

    parsed = None

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        for date_format in formats:
            try:
                parsed = datetime.strptime(value, date_format)
                break
            except ValueError:
                continue

    if parsed is None:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc).isoformat()


DOCUMENT_SETTINGS = {
    "lab_report": {
        "category": "laboratory_report",
        "title": "Laboratory Report",
        "source_type": "lab_scan",
    },
    "prescription": {
        "category": "prescription",
        "title": "Prescription Report",
        "source_type": "prescription_scan",
    },
    "discharge_summary": {
        "category": "discharge_summary",
        "title": "Discharge Summary",
        "source_type": "import",
    },
    "medical_certificate": {
        "category": "medical_certificate",
        "title": "Medical Certificate",
        "source_type": "import",
    },
    "other": {
        "category": "other_document",
        "title": "Medical Document",
        "source_type": "import",
    },
    "unknown": {
        "category": "other_document",
        "title": "Unclassified Medical Document",
        "source_type": "import",
    },
}


def _parse_numeric_value(value: str) -> tuple[str | None, str | None]:
    """Return a numeric string or preserve the original text value."""

    cleaned = value.strip().replace(",", "")

    try:
        number = Decimal(cleaned)
        if number.is_finite():
            return str(number), None
    except InvalidOperation:
        pass

    return None, value.strip()


def build_draft_payload(
    extraction: MedicalReportExtraction | dict[str, Any],
) -> dict[str, Any]:
    """
    Map validated AI extraction into proposed database payloads.

    This function does not insert records into Supabase.
    """

    if isinstance(extraction, dict):
        extraction = MedicalReportExtraction.model_validate(extraction)

    document = extraction.model_dump(mode="json")
    settings = DOCUMENT_SETTINGS[extraction.document_type]

    description_parts = []

    if extraction.facility_name:
        description_parts.append(
            f"Facility: {extraction.facility_name}"
        )

    if extraction.report_date:
        description_parts.append(
            f"Report date: {extraction.report_date}"
        )

    medical_record = {
        "history_layer": "specific",
        "record_category": settings["category"],
        "title": settings["title"],
        "description": "; ".join(description_parts) or None,
        "record_data": {
            "extraction_provider": "gemini",
            "review_status": "draft",
            "extraction": document,
        },
        "source_type": settings["source_type"],
        "record_date": _parse_report_date(extraction.report_date),
    }

    lab_results = []

    for item in extraction.lab_results:
        numeric_value, text_value = _parse_numeric_value(item.result)

        if numeric_value is None and not text_value:
            continue

        if len(item.test_name) > 200:
            raise ValueError("Laboratory test name exceeds 200 characters.")

        if item.unit and len(item.unit) > 40:
            raise ValueError("Laboratory unit exceeds 40 characters.")

        if text_value and len(text_value) > 1000:
            raise ValueError("Laboratory result exceeds 1000 characters.")

        lab_results.append({
            "test_name": item.test_name,
            "value_numeric": numeric_value,
            "value_text": text_value,
            "unit": item.unit,
            "reference_range": (
                {"reported_text": item.reference_range}
                if item.reference_range else {}
            ),
            "is_abnormal": None,
        })

    return {
        "medical_record": medical_record,
        "lab_results": lab_results,
        "medications_for_review": [
            item.model_dump(mode="json")
            for item in extraction.medications
        ],
        "uncertain_items": extraction.uncertain_items,
        "saved_to_database": False,
        "review_required": True,
    }
