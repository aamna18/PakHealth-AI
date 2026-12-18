from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.services.timeline_service import get_patient_id
from app.services.consent_service import (
    grant_consent,
    revoke_consent,
)


router = APIRouter(
    prefix="/api/patients/me/consents",
    tags=["Patient Consent Management"]
)


def require_patient(current_user):

    if current_user["role"] != "patient":
        raise HTTPException(
            403,
            "Only patients can manage their own consent."
        )


@router.post("/{doctor_profile_id}")
def grant_doctor_access(
    doctor_profile_id: str,
    current_user: dict = Depends(get_current_user)
):

    require_patient(current_user)

    patient_id = get_patient_id(current_user["id"])

    return grant_consent(
        patient_id,
        current_user["id"],
        doctor_profile_id
    )


@router.delete("/{doctor_profile_id}")
def revoke_doctor_access(
    doctor_profile_id: str,
    current_user: dict = Depends(get_current_user)
):

    require_patient(current_user)

    patient_id = get_patient_id(current_user["id"])

    return revoke_consent(
        patient_id,
        current_user["id"],
        doctor_profile_id
    )
