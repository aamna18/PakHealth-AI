from fastapi import APIRouter, status

from app.schemas.patient import (
    PatientRegistrationRequest,
    PatientRegistrationResponse,
)
from app.services.patient_service import register_patient


router = APIRouter(
    prefix="/api/patients",
    tags=["Patients"]
)


@router.post(
    "/register",
    response_model=PatientRegistrationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_patient(
    payload: PatientRegistrationRequest,
):
    return register_patient(payload)
