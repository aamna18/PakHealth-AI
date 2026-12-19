from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MedicalRecordCreate(BaseModel):
    history_layer: Literal["general", "specific"] = "specific"
    record_category: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    record_data: dict[str, Any] = Field(default_factory=dict)
    source_type: Literal["manual", "prescription_scan", "lab_scan", "import"] = "manual"
    source_document_path: str | None = Field(default=None, max_length=1000)
    record_date: datetime | None = None


class VitalReadingCreate(BaseModel):
    reading_type: Literal[
        "bp_systolic",
        "bp_diastolic",
        "blood_glucose",
        "temperature",
        "pulse",
        "spo2",
        "weight",
    ]
    value: Decimal = Field(gt=0)
    unit: str = Field(min_length=1, max_length=30)
    medical_record_id: UUID | None = None
    recorded_at: datetime | None = None


class AllergyCreate(BaseModel):
    allergen: str = Field(min_length=2, max_length=200)
    reaction: str | None = Field(default=None, max_length=1000)
    severity: Literal["mild", "moderate", "severe", "unknown"] = "unknown"


class AllergyUpdate(BaseModel):
    allergen: str | None = Field(default=None, min_length=2, max_length=200)
    reaction: str | None = Field(default=None, max_length=1000)
    severity: Literal["mild", "moderate", "severe", "unknown"] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def reject_null_non_nullable_fields(self):
        for field in ("allergen", "severity", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class LabResultCreate(BaseModel):
    medical_record_id: UUID
    test_name: str = Field(min_length=2, max_length=200)
    value_numeric: Decimal | None = None
    value_text: str | None = Field(default=None, max_length=1000)
    unit: str | None = Field(default=None, max_length=40)
    reference_range: dict[str, Any] = Field(default_factory=dict)
    is_abnormal: bool | None = None
    measured_at: datetime | None = None

    @model_validator(mode="after")
    def require_a_result_value(self):
        if self.value_numeric is None and not self.value_text:
            raise ValueError("Provide either value_numeric or value_text.")
        if self.value_numeric is not None and self.value_text:
            raise ValueError("Provide only one of value_numeric or value_text.")
        return self


class PrescriptionItemCreate(BaseModel):
    medicine_name: str = Field(min_length=2, max_length=200)
    active_ingredient: str | None = Field(default=None, max_length=200)
    strength: str | None = Field(default=None, max_length=100)
    dosage: str | None = Field(default=None, max_length=100)
    route: str | None = Field(default=None, max_length=80)
    frequency: str | None = Field(default=None, max_length=100)
    duration: str | None = Field(default=None, max_length=100)
    instructions: str | None = Field(default=None, max_length=1000)


class PrescriptionCreate(BaseModel):
    medical_record_id: UUID
    document_path: str | None = Field(default=None, max_length=1000)
    items: list[PrescriptionItemCreate] = Field(min_length=1, max_length=30)


class EmergencyTokenCreate(BaseModel):
    expires_in_minutes: int = Field(default=15, ge=5, le=60)


class EmergencyAccessRequest(BaseModel):
    token: str = Field(min_length=24, max_length=200)
