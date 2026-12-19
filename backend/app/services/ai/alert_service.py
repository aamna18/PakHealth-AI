from typing import Any

from app.schemas.ai_alerts import (
    SyntheticAlertItem,
    SyntheticAlertResponse,
    SyntheticLabObservation,
)


ABNORMAL_FLAGS = {
    "H",
    "L",
    "HIGH",
    "LOW",
    "ABNORMAL",
    "CRITICAL",
    "↑",
    "↓",
}


def detect_synthetic_alerts(
    observations: list[dict[str, Any]],
) -> dict[str, Any]:

    if not observations:
        raise ValueError("At least one observation is required.")

    if len(observations) > 100:
        raise ValueError("A maximum of 100 observations is supported.")

    validated = [
        SyntheticLabObservation.model_validate(item)
        for item in observations
    ]

    alerts = []

    for item in validated:
        indicator = None
        description = None

        flag = (item.reported_flag or "").strip().upper()

        if flag in ABNORMAL_FLAGS:
            indicator = "reported_abnormal_flag"
            description = (
                f"The source report explicitly marks "
                f"{item.test_name} as {item.reported_flag}."
            )

        elif item.numeric_value is not None:
            if (
                item.reference_low is not None
                and item.numeric_value < item.reference_low
            ):
                indicator = "below_supplied_reference_range"
                description = (
                    f"The reported value is below the supplied "
                    f"reference lower bound of {item.reference_low}."
                )

            elif (
                item.reference_high is not None
                and item.numeric_value > item.reference_high
            ):
                indicator = "above_supplied_reference_range"
                description = (
                    f"The reported value is above the supplied "
                    f"reference upper bound of {item.reference_high}."
                )

        if indicator:
            alerts.append(
                SyntheticAlertItem(
                    record_id=item.record_id,
                    test_name=item.test_name,
                    indicator_type=indicator,
                    description=description,
                    value=item.numeric_value,
                    unit=item.unit,
                    source_text=item.source_text,
                )
            )

    alert_record_ids = {
        alert.record_id for alert in alerts
    }

    all_record_ids = {
        item.record_id for item in validated
    }

    result = SyntheticAlertResponse(
        alerts=alerts,
        records_reviewed=len(all_record_ids),
        records_without_alert=len(
            all_record_ids - alert_record_ids
        ),
        disclaimer=(
            "Demonstration only. These indicators compare synthetic "
            "data with supplied reference ranges or reported flags. "
            "They are not diagnoses, clinical risk assessments or "
            "medical advice."
        ),
    )

    return result.model_dump(mode="json")
