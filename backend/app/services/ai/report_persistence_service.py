from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import HTTPException

from app.database.client import supabase_admin
from app.services.healthcare_service import (
    actor_profile_id,
    get_patient_by_profile,
)
from app.services.ai.record_mapper import (
    DOCUMENT_SETTINGS,
    _parse_report_date,
)


def _one(response: Any) -> dict | None:
    data = getattr(response, "data", None)

    if isinstance(data, dict):
        return data

    if isinstance(data, list) and data:
        return data[0]

    return None


def ensure_demo_patient(user: Any) -> tuple[str, str]:
    """Verify that the authenticated user owns a designated demo patient account."""

    profile_id = actor_profile_id(user)

    try:
        response = (
            supabase_admin.table("profiles")
            .select("id, role, is_demo")
            .eq("id", profile_id)
            .limit(1)
            .execute()
        )
        profile = _one(response)

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to verify demo account.",
        ) from exc

    if (
        not profile
        or profile.get("role") != "patient"
        or profile.get("is_demo") is not True
    ):
        raise HTTPException(
            status_code=403,
            detail="This feature is restricted to designated synthetic demo accounts.",
        )

    patient = get_patient_by_profile(profile_id)

    return profile_id, str(patient["id"])


def create_demo_report_draft(
    user: Any,
    extraction: dict,
) -> dict:
    """Save extracted synthetic data as a short-lived review draft."""

    _, patient_id = ensure_demo_patient(user)

    try:
        response = (
            supabase_admin.table("ai_demo_report_drafts")
            .insert({
                "patient_id": patient_id,
                "extraction": extraction,
            })
            .select("id, expires_at")
            .execute()
        )

        draft = _one(response)

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to save the synthetic report draft.",
        ) from exc

    if not draft:
        raise HTTPException(
            status_code=503,
            detail="Draft creation returned no database record.",
        )

    return draft


def _parse_result_value(value: str) -> tuple[str | None, str | None]:
    """Preserve numeric results as numeric values and other results as text."""

    cleaned = value.strip().replace(",", "")

    try:
        number = Decimal(cleaned)

        if number.is_finite():
            return str(number), None

    except (InvalidOperation, ValueError):
        pass

    return None, value.strip()


def save_confirmed_demo_report(
    review: Any,
    user: Any,
) -> dict:
    """Save a patient-confirmed synthetic report through the atomic SQL function."""

    profile_id, _ = ensure_demo_patient(user)

    document_settings = DOCUMENT_SETTINGS[review.document_type]

    description_parts = []

    if review.facility_name:
        description_parts.append(
            f"Facility: {review.facility_name}"
        )

    if review.report_date:
        description_parts.append(
            f"Report date: {review.report_date}"
        )

    parsed_date = _parse_report_date(review.report_date)

    reviewed_data = review.model_dump(
        mode="json",
        exclude={"draft_id"},
    )

    record_payload = {
        "history_layer": review.history_layer,
        "record_category": document_settings["category"],
        "title": document_settings["title"],
        "description": "; ".join(description_parts) or None,
        "record_data": {
            "extraction_provider": "gemini",
            "review_status": "patient_confirmed",
            "synthetic_demo": True,
            "review": reviewed_data,
            "medications": [
                item.model_dump(mode="json")
                for item in review.medications
            ],
            "other_fields": review.other_fields,
            "uncertain_items": review.uncertain_items,
        },
        "source_type": document_settings["source_type"],
        "record_date": parsed_date,
    }

    lab_results = []

    for item in review.lab_results:
        numeric_value, text_value = _parse_result_value(item.result)

        lab_results.append({
            "test_name": item.test_name,
            "value_numeric": numeric_value,
            "value_text": text_value,
            "unit": item.unit,
            "reference_range": (
                {"reported_text": item.reference_range}
                if item.reference_range
                else {}
            ),
        })

    try:
        response = supabase_admin.rpc(
            "confirm_ai_demo_report",
            {
                "p_actor_profile_id": profile_id,
                "p_draft_id": str(review.draft_id),
                "p_record": record_payload,
                "p_lab_results": lab_results,
            },
        ).execute()

        result = response.data

    except Exception as exc:
        error_code = getattr(exc, "code", None)

        if error_code == "22023":
            raise HTTPException(
                status_code=409,
                detail="The report draft is invalid, expired or already used.",
            ) from exc

        if error_code == "42501":
            raise HTTPException(
                status_code=403,
                detail="This demo account is not authorised to save the report.",
            ) from exc

        raise HTTPException(
            status_code=503,
            detail="Unable to save the confirmed synthetic report.",
        ) from exc

    if not result:
        raise HTTPException(
            status_code=503,
            detail="Database confirmation returned no result.",
        )

    return result
