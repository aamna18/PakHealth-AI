from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

from app.api.auth import router as auth_router
from app.api.patients import router as patients_router
from app.database.client import supabase_admin
from app.api.timeline import router as timeline_router
from app.api.consents import router as consent_router
from app.api.doctors import router as doctors_router
from app.api.healthcare import router as healthcare_router
from app.api.ai import router as ai_router

app = FastAPI(
    title="PakHealth AI",
    description="AI-powered digital healthcare backend",
    version="1.0.0"
)


allowed_origins = [
    origin.strip()
    for origin in settings.cors_allowed_origins.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


app.include_router(auth_router)
app.include_router(patients_router)
app.include_router(timeline_router)
app.include_router(consent_router)
app.include_router(doctors_router)
app.include_router(healthcare_router)
app.include_router(ai_router)

@app.get("/")
def home():
    return {
        "project": "PakHealth AI",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "PakHealth AI Backend"
    }


@app.get("/health/database")
def database_health():
    try:
        supabase_admin.table("profiles").select("id").limit(1).execute()

        return {
            "status": "connected",
            "database": "Supabase PostgreSQL"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable"
        )
