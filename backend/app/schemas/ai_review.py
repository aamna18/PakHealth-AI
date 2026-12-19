from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReviewedLabResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    test_name: str = Field(min_length=2, max_length=200)
    result: str = Field(min_length=1, max_length=1000)
    unit: str | None = Field(default=None, max_length=40)
    reference_range: str | None = Field(default=None, max_length=200)
    reported_flag: str | None = Field(default=None, max_length=50)
    source_text: str = ""


class ReviewedMedication(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=200)
    strength: str | None = None
    dosage: str | None = None
    route: str | None = None
    frequency: str | None = None
    duration: str | None = None


class MedicalReportReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft_id: UUID

    document_type: Literal[
        "lab_report",
        "prescription",
        "discharge_summary",
        "medical_certificate",
        "other",
        "unknown",
    ]

    patient_name: str | None = None
    report_date: str | None = None
    facility_name: str | None = None

    history_layer: Literal["general", "specific"] = "specific"

    lab_results: list[ReviewedLabResult] = Field(
        default_factory=list,
        max_length=100,
    )

    medications: list[ReviewedMedication] = Field(
        default_factory=list,
        max_length=50,
    )

    other_fields: list[dict[str, Any]] = Field(default_factory=list)
    uncertain_items: list[str] = Field(default_factory=list)

    patient_confirmed: bool = False

    @model_validator(mode="after")
    def require_confirmation(self):
        if not self.patient_confirmed:
            raise ValueError(
                "Patient confirmation is required before submission."
            )

        return self
