from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SyntheticLabObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_id: str = Field(min_length=1, max_length=80)
    test_name: str = Field(min_length=2, max_length=200)

    numeric_value: float | None = None
    unit: str | None = None

    reference_low: float | None = None
    reference_high: float | None = None

    reported_flag: str | None = None
    source_text: str = ""

    @model_validator(mode="after")
    def validate_reference_range(self):
        if (
            self.reference_low is not None
            and self.reference_high is not None
            and self.reference_low > self.reference_high
        ):
            raise ValueError(
                "Reference lower bound cannot exceed upper bound."
            )
        return self


class SyntheticAlertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observations: list[SyntheticLabObservation] = Field(
        min_length=1,
        max_length=100,
    )


class SyntheticAlertItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_id: str
    test_name: str

    indicator_type: Literal[
        "reported_abnormal_flag",
        "below_supplied_reference_range",
        "above_supplied_reference_range",
    ]

    description: str
    value: float | None = None
    unit: str | None = None
    source_text: str = ""


class SyntheticAlertResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alerts: list[SyntheticAlertItem] = Field(default_factory=list)
    records_reviewed: int
    records_without_alert: int
    disclaimer: str
