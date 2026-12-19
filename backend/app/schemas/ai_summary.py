from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class SyntheticHistoryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_id: str = Field(min_length=1, max_length=80)
    record_date: str | None = Field(default=None, max_length=50)

    record_type: Literal[
        "medical_record",
        "lab_result",
        "vital_reading",
        "allergy",
        "prescription",
        "other",
    ]

    title: str = Field(min_length=1, max_length=200)
    details: dict[str, Any] = Field(default_factory=dict)


class SyntheticHistorySummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    records: list[SyntheticHistoryRecord] = Field(
        min_length=1,
        max_length=50,
    )


class HistoryTimelineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_date: str | None = None
    summary: str
    source_record_ids: list[str] = Field(default_factory=list)


class MedicalHistorySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_summary: str
    timeline: list[HistoryTimelineItem] = Field(
        default_factory=list
    )
    documented_facts: list[str] = Field(default_factory=list)
    missing_or_unclear_information: list[str] = Field(
        default_factory=list
    )
    source_record_ids: list[str] = Field(default_factory=list)
