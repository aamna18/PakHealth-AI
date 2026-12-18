from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.services.timeline_service import get_doctor_timeline


router = APIRouter(
    prefix="/api/doctors",
    tags=["Doctor Access"]
)


@router.get("/patients/{patient_id}/timeline")
def doctor_view_timeline(
    patient_id: UUID,
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "doctor":
        raise HTTPException(
            403,
            "Only authorized doctors can access this endpoint."
        )

    return get_doctor_timeline(
        str(patient_id),
        current_user["id"]
    )
