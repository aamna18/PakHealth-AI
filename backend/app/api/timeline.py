from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.schemas.timeline import PatientTimelineResponse
from app.services.timeline_service import (
    get_patient_id,
    get_patient_timeline,
)


router = APIRouter(
    prefix="/api/patients",
    tags=["Medical Timeline"]
)


@router.get(
    "/me/timeline",
    response_model=PatientTimelineResponse
)
def get_my_timeline(
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "patient":
        raise HTTPException(
            status_code=403,
            detail="Only patients can access this endpoint."
        )

    patient_id = get_patient_id(current_user["id"])

    timeline = get_patient_timeline(patient_id)

    return {
        "patient_id": patient_id,
        "viewer_role": "patient",
        "general_history": timeline["general_history"],
        "specific_history": timeline["specific_history"],
        "specific_history_visible": True,
        "total_records": timeline["total_records"]
    }
