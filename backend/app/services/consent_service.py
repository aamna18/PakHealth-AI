import logging
from datetime import datetime, timezone

from fastapi import HTTPException

from app.database.client import supabase_admin

logger = logging.getLogger(__name__)


def validate_doctor(doctor_profile_id: str):

    response = (
        supabase_admin.table("profiles")
        .select("id, full_name, role")
        .eq("id", doctor_profile_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(404, "Doctor profile not found.")

    doctor = response.data[0]

    if doctor["role"] != "doctor":
        raise HTTPException(
            400,
            "Selected profile is not a doctor."
        )

    return doctor


def write_audit_log(patient_id, actor_id, action, consent_id):
    try:
        supabase_admin.table("audit_logs").insert({
            "patient_id": str(patient_id),
            "actor_profile_id": str(actor_id),
            "action": action,
            "resource_type": "doctor_patient_consent",
            "resource_id": str(consent_id),
            "metadata": {},
        }).execute()

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to write audit log."
        ) from exc


def grant_consent(patient_id, patient_profile_id, doctor_profile_id):

    doctor = validate_doctor(doctor_profile_id)

    now = datetime.now(timezone.utc).isoformat()

    result = (
        supabase_admin.table("doctor_patient_consents")
        .upsert({
            "patient_id": patient_id,
            "doctor_profile_id": doctor_profile_id,
            "specific_history_access": True,
            "granted_at": now,
            "revoked_at": None,
            "expires_at": None
        }, on_conflict="patient_id,doctor_profile_id")
        .execute()
    )

    if not result.data:
        raise HTTPException(500, "Unable to update consent.")

    consent = result.data[0]

    write_audit_log(
        patient_id,
        patient_profile_id,
        "specific_history_access_granted",
        consent["id"]
    )

    return {
        "status": "granted",
        "doctor_id": doctor_profile_id,
        "doctor_name": doctor["full_name"],
        "specific_history_access": True
    }


def revoke_consent(patient_id, patient_profile_id, doctor_profile_id):

    validate_doctor(doctor_profile_id)

    existing = (
        supabase_admin.table("doctor_patient_consents")
        .select("id")
        .eq("patient_id", patient_id)
        .eq("doctor_profile_id", doctor_profile_id)
        .limit(1)
        .execute()
    )

    if not existing.data:
        raise HTTPException(
            404,
            "No consent record exists for this doctor."
        )

    consent_id = existing.data[0]["id"]

    now = datetime.now(timezone.utc).isoformat()

    supabase_admin.table("doctor_patient_consents").update({
        "specific_history_access": False,
        "revoked_at": now
    }).eq("id", consent_id).execute()

    write_audit_log(
        patient_id,
        patient_profile_id,
        "specific_history_access_revoked",
        consent_id
    )

    return {
        "status": "revoked",
        "doctor_id": doctor_profile_id,
        "specific_history_access": False
    }


def has_active_consent(patient_id, doctor_profile_id):

    response = (
        supabase_admin.table("doctor_patient_consents")
        .select(
            "specific_history_access, revoked_at, expires_at"
        )
        .eq("patient_id", patient_id)
        .eq("doctor_profile_id", doctor_profile_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        return False

    consent = response.data[0]

    if not consent["specific_history_access"]:
        return False

    if consent["revoked_at"] is not None:
        return False

    expiry = consent["expires_at"]

    if expiry is not None:
        expires_at = datetime.fromisoformat(
            expiry.replace("Z", "+00:00")
        )

        if expires_at <= datetime.now(timezone.utc):
            return False

    return True
