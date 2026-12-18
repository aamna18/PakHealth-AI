from fastapi import HTTPException

from app.database.client import supabase_admin


def get_patient_id(profile_id: str) -> str:

    response = (
        supabase_admin.table("patients")
        .select("id")
        .eq("profile_id", profile_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=404,
            detail="Patient record not found."
        )

    return str(response.data[0]["id"])


def get_patient_timeline(patient_id: str) -> dict:

    response = (
        supabase_admin.table("medical_records")
        .select(
            "id, patient_id, history_layer, record_category, "
            "title, description, record_data, source_type, "
            "verification_status, record_date, created_at"
        )
        .eq("patient_id", patient_id)
        .eq("verification_status", "verified")
        .order("record_date", desc=True)
        .execute()
    )

    records = response.data or []

    general_history = [
        record for record in records
        if record["history_layer"] == "general"
    ]

    specific_history = [
        record for record in records
        if record["history_layer"] == "specific"
    ]

    return {
        "patient_id": patient_id,
        "general_history": general_history,
        "specific_history": specific_history,
        "total_records": len(records)
    }

def get_doctor_timeline(patient_id: str, doctor_profile_id: str):

    from app.services.consent_service import has_active_consent
    from fastapi import HTTPException

    patient = (
        supabase_admin.table("patients")
        .select("id")
        .eq("id", patient_id)
        .limit(1)
        .execute()
    )

    if not patient.data:
        raise HTTPException(404, "Patient not found.")

    base_query = (
        supabase_admin.table("medical_records")
        .select("*")
        .eq("patient_id", patient_id)
        .eq("verification_status", "verified")
    )

    general = (
        base_query
        .eq("history_layer", "general")
        .order("record_date", desc=True)
        .execute()
    )

    access_granted = has_active_consent(
        patient_id,
        doctor_profile_id
    )

    specific_records = []

    if access_granted:
        specific = (
            supabase_admin.table("medical_records")
            .select("*")
            .eq("patient_id", patient_id)
            .eq("history_layer", "specific")
            .eq("verification_status", "verified")
            .order("record_date", desc=True)
            .execute()
        )

        specific_records = specific.data or []

    general_records = general.data or []

    return {
        "patient_id": patient_id,
        "viewer_role": "doctor",
        "general_history": general_records,
        "specific_history": specific_records,
        "specific_history_visible": access_granted,
        "total_records": len(general_records) + len(specific_records)
    }