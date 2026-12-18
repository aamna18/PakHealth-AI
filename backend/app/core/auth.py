import httpx

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings
from app.database.client import supabase_admin


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:

    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Authentication token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    try:
        response = httpx.get(
            f"{settings.supabase_url}/auth/v1/user",
            headers={
                "apikey": settings.supabase_publishable_key.get_secret_value(),
                "Authorization": f"Bearer {token}",
            },
            timeout=10,
        )

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable."
        ) from exc

    if response.status_code != 200:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        auth_user = response.json()
        user_id = auth_user["id"]

        profile = (
            supabase_admin.table("profiles")
            .select("id, full_name, role")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve user profile."
        ) from exc

    if not profile.data:
        raise HTTPException(
            status_code=403,
            detail="Application profile not found."
        )

    return profile.data[0]
