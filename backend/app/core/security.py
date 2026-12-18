import hashlib
import hmac
import re

from app.core.config import settings


CNIC_PATTERN = re.compile(
    r"^(?:[0-9]{13}|[0-9]{5}-[0-9]{7}-[0-9])$"
)


def normalize_cnic(cnic: str) -> str:
    """Validate Pakistani CNIC format and remove hyphens."""

    cnic = cnic.strip()

    if not CNIC_PATTERN.fullmatch(cnic):
        raise ValueError(
            "Invalid CNIC format. Expected 12345-1234567-1."
        )

    return cnic.replace("-", "")


def hash_cnic(cnic: str) -> str:
    """Generate a deterministic, keyed SHA-256 HMAC."""

    normalized = normalize_cnic(cnic)

    secret = settings.cnic_hash_secret.get_secret_value()

    return hmac.new(
        secret.encode("utf-8"),
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def cnic_last4(cnic: str) -> str:
    """Return only the last four CNIC digits."""

    return normalize_cnic(cnic)[-4:]
