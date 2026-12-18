import re
from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
)

from app.core.security import normalize_cnic


class PatientRegistrationRequest(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=120)

    email: str = Field(min_length=5, max_length=254)

    password: SecretStr = Field(
        min_length=10,
        max_length=128
    )

    cnic: str

    blood_group: Literal[
        "A+", "A-", "B+", "B-",
        "AB+", "AB-", "O+", "O-"
    ] | None = None

    date_of_birth: date | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Invalid email address")

        return value

    @field_validator("cnic")
    @classmethod
    def validate_cnic(cls, value: str) -> str:
        return normalize_cnic(value)


class PatientRegistrationResponse(BaseModel):

    patient_id: str
    profile_id: str
    email: str
    cnic_last4: str
    status: str
    message: str
