from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class MedicalRecordResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    patient_id: str
    history_layer: Literal["general", "specific"]
    record_category: str
    title: str
    description: str | None = None
    record_data: dict[str, Any] = {}
    source_type: str
    verification_status: str
    record_date: datetime
    created_at: datetime


class PatientTimelineResponse(BaseModel):
    patient_id: str
    viewer_role: str
    general_history: list[MedicalRecordResponse]
    specific_history: list[MedicalRecordResponse]
    specific_history_visible: bool
    total_records: int
