from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.ai_summary import SyntheticHistoryRecord


class SyntheticAssistantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=3, max_length=1000)

    records: list[SyntheticHistoryRecord] = Field(
        min_length=1,
        max_length=50,
    )


class AssistantEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_record_id: str
    relevant_information: str


class SyntheticAssistantResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str
    used_record_ids: list[str] = Field(default_factory=list)
    evidence: list[AssistantEvidence] = Field(default_factory=list)
    response_status: str
    disclaimer: str
