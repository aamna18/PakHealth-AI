import json
from typing import Any


MAX_RECORDS = 50
MAX_PAYLOAD_CHARS = 100_000


def validate_synthetic_records(
    records: list[dict[str, Any]],
) -> set[str]:
    if not records:
        raise ValueError("At least one synthetic record is required.")

    if len(records) > MAX_RECORDS:
        raise ValueError("A maximum of 50 records is supported.")

    record_ids = []

    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Every record must be a JSON object.")

        record_id = record.get("record_id")

        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError("Every record must have a valid record ID.")

        record_ids.append(record_id)

    if len(record_ids) != len(set(record_ids)):
        raise ValueError("Duplicate record IDs are not permitted.")

    try:
        payload = json.dumps(
            records,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("Records must contain valid JSON data.") from exc

    if len(payload) > MAX_PAYLOAD_CHARS:
        raise ValueError("Combined record data exceeds the 100 KB limit.")

    return set(record_ids)
