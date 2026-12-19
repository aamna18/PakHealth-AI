import pytest
from pydantic import ValidationError

from app.schemas.healthcare import (
    AllergyCreate,
    AllergyUpdate,
    MedicalRecordCreate,
    VitalReadingCreate,
)


def test_unknown_allergy_severity_is_supported():
    allergy = AllergyCreate(allergen="Synthetic pollen")

    assert allergy.severity == "unknown"


@pytest.mark.parametrize("payload", [{"severity": None}, {"allergen": None}, {"is_active": None}])
def test_allergy_patch_rejects_null_for_non_nullable_fields(payload):
    with pytest.raises(ValidationError):
        AllergyUpdate.model_validate(payload)


@pytest.mark.parametrize(
    ("model", "payload"),
    [
        (VitalReadingCreate, {"reading_type": "unknown", "value": 1, "unit": "x"}),
        (
            MedicalRecordCreate,
            {"record_category": "test", "title": "Synthetic", "source_type": "unknown"},
        ),
    ],
)
def test_healthcare_fields_reject_values_not_supported_by_database(model, payload):
    with pytest.raises(ValidationError):
        model.model_validate(payload)
