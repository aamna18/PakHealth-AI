from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException

from app.database.client import supabase_admin


def _rows(response: Any) -> list[dict]:
    data = getattr(response, "data", None) or []
    if isinstance(data, dict):
        return [data]
    return list(data)


def _one(response: Any) -> dict | None:
    rows = _rows(response)
    return rows[0] if rows else None


def actor_profile_id(user: Any) -> str:
    value = user.get("id") if isinstance(user, dict) else getattr(user, "id", None)
    if not value:
        raise HTTPException(status_code=401, detail="Authenticated profile is unavailable.")
    return str(value)


def actor_role(user: Any) -> str:
    value = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
    return str(value or "").lower()


def require_role(user: Any, *allowed_roles: str) -> str:
    role = actor_role(user)
    if role not in allowed_roles:
        raise HTTPException(status_code=403, detail="Your role is not authorised for this operation.")
    return role


def get_patient_by_profile(profile_id: str) -> dict:
    try:
        row = _one(
            supabase_admin.table("patients")
            .select("id, profile_id, blood_group, date_of_birth")
            .eq("profile_id", profile_id)
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Unable to retrieve patient profile.") from exc
    if not row:
        raise HTTPException(status_code=404, detail="Patient profile not found.")
    return row


def get_patient(patient_id: str) -> dict:
    try:
        row = _one(
            supabase_admin.table("patients")
            .select("id, profile_id, blood_group, date_of_birth")
            .eq("id", patient_id)
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Unable to retrieve patient.") from exc
    if not row:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return row


def has_active_consent(patient_id: str, doctor_profile_id: str) -> bool:
    try:
        rows = _rows(
            supabase_admin.table("doctor_patient_consents")
            .select("specific_history_access, revoked_at, expires_at")
            .eq("patient_id", patient_id)
            .eq("doctor_profile_id", doctor_profile_id)
            .eq("specific_history_access", True)
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Unable to verify patient consent.") from exc

    now = datetime.now(timezone.utc)
    for consent in rows:
        if consent.get("revoked_at") is not None:
            continue
        expiry = consent.get("expires_at")
        if expiry:
            try:
                expiry_dt = datetime.fromisoformat(str(expiry).replace("Z", "+00:00"))
                if expiry_dt.tzinfo is None:
                    expiry_dt = expiry_dt.replace(tzinfo=timezone.utc)
                if expiry_dt <= now:
                    continue
            except ValueError:
                continue
        return True
    return False


def ensure_patient_access(patient_id: str, user: Any, *, consent_required: bool = True) -> tuple[dict, bool]:
    """Return (patient row, has_consent). Patient owns own row; doctors need consent unless explicitly relaxed."""
    role = require_role(user, "patient", "doctor")
    profile_id = actor_profile_id(user)
    patient = get_patient(patient_id)

    if role == "patient":
        if str(patient.get("profile_id")) != profile_id:
            raise HTTPException(status_code=403, detail="Patients may access only their own records.")
        return patient, True

    consent = has_active_consent(patient_id, profile_id)
    if consent_required and not consent:
        raise HTTPException(status_code=403, detail="Active patient consent is required for this information.")
    return patient, consent


def ensure_medical_record_belongs_to_patient(record_id: str, patient_id: str) -> dict:
    try:
        row = _one(
            supabase_admin.table("medical_records")
            .select("id, patient_id, history_layer, verification_status")
            .eq("id", record_id)
            .eq("patient_id", patient_id)
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Unable to validate medical record.") from exc
    if not row:
        raise HTTPException(status_code=404, detail="Medical record not found for this patient.")
    return row


def write_audit_log(
    *, patient_id: str | None, actor_id: str | None, action: str,
    resource_type: str, resource_id: str | None = None, metadata: dict | None = None,
) -> None:
    payload = {
        "patient_id": patient_id,
        "actor_profile_id": actor_id,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "metadata": metadata or {},
    }
    try:
        supabase_admin.table("audit_logs").insert(payload).execute()
    except Exception as exc:
        # Do not silently claim a sensitive action was audited if the audit write failed.
        raise HTTPException(status_code=503, detail="The operation could not be fully audited.") from exc


def insert_one(table: str, payload: dict, error_message: str) -> dict:
    try:
        row = _one(supabase_admin.table(table).insert(payload).select("*").execute())
    except Exception as exc:
        raise HTTPException(status_code=503, detail=error_message) from exc
    if not row:
        raise HTTPException(status_code=503, detail=error_message)
    return row


def select_many(query: Any, error_message: str) -> list[dict]:
    try:
        return _rows(query.execute())
    except Exception as exc:
        raise HTTPException(status_code=503, detail=error_message) from exc


def update_one(table: str, payload: dict, filters: dict[str, str], error_message: str) -> dict:
    try:
        query = supabase_admin.table(table).update(payload)
        for key, value in filters.items():
            query = query.eq(key, value)
        row = _one(query.select("*").execute())
    except Exception as exc:
        raise HTTPException(status_code=503, detail=error_message) from exc
    if not row:
        raise HTTPException(status_code=404, detail="Record not found.")
    return row
