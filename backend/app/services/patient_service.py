import logging

from fastapi import HTTPException

from app.core.security import hash_cnic, cnic_last4
from app.database.client import supabase_admin
from app.schemas.patient import (
    PatientRegistrationRequest,
    PatientRegistrationResponse,
)

logger = logging.getLogger(__name__)


def register_patient(
    payload: PatientRegistrationRequest,
) -> PatientRegistrationResponse:

    cnic_hash = hash_cnic(payload.cnic)

    # 1. Check whether CNIC already exists.
    existing = (
        supabase_admin.table("patients")
        .select("id")
        .eq("cnic_lookup_hash", cnic_hash)
        .limit(1)
        .execute()
    )

    if existing.data:
        raise HTTPException(
            status_code=409,
            detail="A patient with this CNIC is already registered."
        )

    user_id = None

    try:
        # 2. Create Supabase Auth account.
        # Automatic confirmation is for synthetic hackathon accounts only.
        auth_response = supabase_admin.auth.admin.create_user({
            "email": payload.email,
            "password": payload.password.get_secret_value(),
            "email_confirm": True,
            "user_metadata": {
                "full_name": payload.full_name,
                "role": "patient"
            }
        })

        user_id = str(auth_response.user.id)

        # 3. Create patient profile.
        supabase_admin.table("profiles").insert({
            "id": user_id,
            "full_name": payload.full_name,
            "role": "patient"
        }).execute()

        # 4. Create patient record.
        patient_response = (
            supabase_admin.table("patients")
            .insert({
                "profile_id": user_id,
                "cnic_lookup_hash": cnic_hash,
                "cnic_last4": cnic_last4(payload.cnic),
                "blood_group": payload.blood_group,
                "date_of_birth": (
                    payload.date_of_birth.isoformat()
                    if payload.date_of_birth else None
                )
            })
            .select("id")
            .single()
            .execute()
        )

        patient_id = str(patient_response.data["id"])

        # 5. Return safe registration response.
        return PatientRegistrationResponse(
            patient_id=patient_id,
            profile_id=user_id,
            email=payload.email,
            cnic_last4=cnic_last4(payload.cnic),
            status="registered",
            message="Patient registered successfully."
        )

    except Exception as exc:

        # Attempt to roll back partially created records.
        if user_id:
            try:
                supabase_admin.table("patients").delete().eq(
                    "profile_id", user_id
                ).execute()

                supabase_admin.table("profiles").delete().eq(
                    "id", user_id
                ).execute()

                supabase_admin.auth.admin.delete_user(user_id)

            except Exception:
                logger.exception(
                    "Registration rollback failed. Manual reconciliation required."
                )

        error_text = str(exc).lower()

        if any(word in error_text for word in [
            "already registered",
            "already been registered",
            "duplicate key",
            "unique constraint"
        ]):
            raise HTTPException(
                status_code=409,
                detail="Email or CNIC is already registered."
            ) from exc

        logger.exception("Patient registration failed")

        raise HTTPException(
            status_code=500,
            detail="Patient registration failed. Please try again."
        ) from exc
