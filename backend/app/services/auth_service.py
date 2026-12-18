import logging

import httpx
from fastapi import HTTPException

from app.core.config import settings
from app.database.client import supabase_admin
from app.schemas.auth import LoginRequest

logger = logging.getLogger(__name__)


def login_user(payload: LoginRequest) -> dict:

    # Authenticate directly with Supabase Auth.
    auth_url = (
        f"{settings.supabase_url.rstrip('/')}"
        "/auth/v1/token?grant_type=password"
    )

    try:
        response = httpx.post(
            auth_url,
            headers={
                "apikey": settings.supabase_publishable_key.get_secret_value(),
                "Content-Type": "application/json",
            },
            json={
                "email": payload.email,
                "password": payload.password.get_secret_value(),
            },
            timeout=15,
        )

    except httpx.RequestError as exc:
        logger.error("Supabase Auth service is unavailable.")

        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable.",
        ) from exc

    # Invalid email or password.
    if response.status_code in (400, 401):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    if response.status_code == 429:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Please try again later.",
        )

    if response.status_code >= 500:
        raise HTTPException(
            status_code=503,
            detail="Authentication service temporarily unavailable.",
        )

    if not response.is_success:
        logger.error(
            "Unexpected Supabase Auth response: %s",
            response.status_code,
        )

        raise HTTPException(
            status_code=502,
            detail="Authentication request could not be completed.",
        )

    try:
        auth_data = response.json()
        auth_user = auth_data["user"]
        access_token = auth_data["access_token"]

        if not access_token or not auth_user.get("id"):
            raise ValueError("Incomplete authentication response.")

    except (ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=502,
            detail="Invalid response from authentication service.",
        )

    user_id = str(auth_user["id"])

    # Retrieve application role from trusted PostgreSQL data.
    try:
        profile = (
            supabase_admin.table("profiles")
            .select("id, full_name, role")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )

    except Exception as exc:
        logger.exception("Unable to retrieve application profile.")

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve user profile.",
        ) from exc

    if not profile.data:
        raise HTTPException(
            status_code=403,
            detail="Application profile not found.",
        )

    user_profile = profile.data[0]

    return {
        "access_token": access_token,
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "expires_in": auth_data["expires_in"],
        "user": {
            "id": user_profile["id"],
            "full_name": user_profile["full_name"],
            "email": auth_user["email"],
            "role": user_profile["role"],
        },
    }
