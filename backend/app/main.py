from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.patients import router as patients_router
from app.database.client import supabase_admin
from app.api.timeline import router as timeline_router
from app.api.consents import router as consent_router
from app.api.doctors import router as doctors_router
from app.api.healthcare import router as healthcare_router

app = FastAPI(
    title="PakHealth AI",
    description="AI-powered digital healthcare backend",
    version="1.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(patients_router)
app.include_router(timeline_router)
app.include_router(consent_router)
app.include_router(doctors_router)
app.include_router(healthcare_router)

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
