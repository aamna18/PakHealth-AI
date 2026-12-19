from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LabResultExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    test_name: str = Field(description="Name of the laboratory test")
    result: str = Field(description="Result exactly as printed")
    unit: str | None = None
    reference_range: str | None = None
    reported_flag: str | None = None
    source_text: str = ""


class MedicationExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    strength: str | None = None
    dosage: str | None = None
    route: str | None = None
    frequency: str | None = None
    duration: str | None = None


class OtherFieldExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_name: str
    value: str
    source_text: str = ""


class MedicalReportExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: Literal[
        "lab_report",
        "prescription",
        "discharge_summary",
        "medical_certificate",
        "other",
        "unknown",
    ] = "unknown"

    full_text: str = ""
    patient_name: str | None = None
    report_date: str | None = None
    facility_name: str | None = None

    lab_results: list[LabResultExtraction] = Field(
        default_factory=list
    )

    medications: list[MedicationExtraction] = Field(
        default_factory=list
    )

    other_fields: list[OtherFieldExtraction] = Field(
        default_factory=list
    )

    uncertain_items: list[str] = Field(
        default_factory=list
    )
