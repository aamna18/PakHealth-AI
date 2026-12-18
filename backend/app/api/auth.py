from fastapi import APIRouter, Depends

from app.core.auth import get_current_user
from app.schemas.auth import LoginRequest, LoginResponse
from app.services.auth_service import login_user


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest):
    return login_user(payload)


@router.get("/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user),
):
    return {
        "status": "authenticated",
        "user": current_user,
    }
