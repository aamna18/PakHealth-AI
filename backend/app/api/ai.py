from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from app.core.auth import get_current_user
from app.core.config import settings
from app.schemas.ai_review import MedicalReportReview
from app.schemas.ai_summary import SyntheticHistorySummaryRequest
from app.schemas.ai_alerts import SyntheticAlertRequest
from app.schemas.ai_assistant import SyntheticAssistantRequest
from app.services.ai.alert_service import detect_synthetic_alerts
from app.services.ai.assistant_service import (
    GeminiAssistantError,
    answer_synthetic_question,
)

from app.services.healthcare_service import require_role
from app.services.ai.report_persistence_service import (
    ensure_demo_patient,
    create_demo_report_draft,
    save_confirmed_demo_report,
)

from app.services.ai.gemini_service import (
    GeminiExtractionError,
    extract_synthetic_report,
)

from app.services.ai.record_mapper import build_draft_payload

from app.services.ai.history_summary_service import (
    GeminiSummaryError,
    summarize_synthetic_history,
)




def require_ai_demo_mode():
    if not settings.ai_demo_mode:
        raise HTTPException(
            status_code=503,
            detail="AI demonstration endpoints are disabled.",
        )

router = APIRouter(
    prefix="/api/ai",
    tags=["AI Services"],
    dependencies=[Depends(require_ai_demo_mode)],
)

MAX_FILE_SIZE = 15 * 1024 * 1024

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
}


def _has_valid_file_signature(data: bytes, mime_type: str) -> bool:
    """Verify uploaded content against its declared MIME type."""

    if mime_type == "application/pdf":
        return data.startswith(b"%PDF-")

    if mime_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")

    if mime_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")

    if mime_type == "image/webp":
        return (
            len(data) >= 12
            and data[:4] == b"RIFF"
            and data[8:12] == b"WEBP"
        )

    return False


@router.post(
    "/extract-report",
    summary="Extract a synthetic medical report for review",
)
async def extract_report(
    file: UploadFile = File(...),
    current_user: Any = Depends(get_current_user),
):
    require_role(current_user, "patient")

    content_type = (
        (file.content_type or "").split(";")[0].strip().lower()
    )

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, JPEG, PNG and WebP files are supported.",
        )

    file_bytes = await file.read(MAX_FILE_SIZE + 1)
    await file.close()

    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded document is empty.",
        )

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Document exceeds the 15 MB limit.",
        )

    if not _has_valid_file_signature(file_bytes, content_type):
        raise HTTPException(
            status_code=415,
            detail="File content does not match its declared file type.",
        )

    # Require a designated demo account before sending content to Gemini.
    ensure_demo_patient(current_user)

    try:
        extraction = await run_in_threadpool(
            extract_synthetic_report,
            file_bytes,
            content_type,
        )

        draft_metadata = create_demo_report_draft(
            current_user,
            extraction,
        )
        draft = build_draft_payload(extraction)

        return {
            "status": "extracted_for_review",
            "draft_saved_to_database": True,
            "medical_record_saved": False,
            "review_required": True,
            "draft_id": draft_metadata["id"],
            "draft_expires_at": draft_metadata["expires_at"],
            "draft": draft,
        }

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except GeminiExtractionError as exc:
        raise HTTPException(
            status_code=502,
            detail="Gemini document extraction failed.",
        ) from exc


@router.post(
    "/review-report",
    summary="Confirm reviewed synthetic report data",
)
def confirm_report_review(
    review: MedicalReportReview,
    current_user: Any = Depends(get_current_user),
):
    require_role(current_user, "patient")

    result = save_confirmed_demo_report(review, current_user)

    return {
        "status": "saved_for_demo",
        "persistence_enabled": True,
        "synthetic_demo": True,
        "message": (
            "Patient-confirmed synthetic report saved successfully. "
            "Medical record remains pending verification."
        ),
        "data": result,
    }


@router.post(
    "/summarize-history",
    summary="Summarize synthetic medical history records",
)
async def summarize_history(
    request: SyntheticHistorySummaryRequest,
    current_user: Any = Depends(get_current_user),
):
    require_role(current_user, "patient")

    records = [
        record.model_dump(mode="json")
        for record in request.records
    ]

    try:
        summary = await run_in_threadpool(
            summarize_synthetic_history,
            records,
        )

        return {
            "status": "summary_generated",
            "data_source": "synthetic_records",
            "saved_to_database": False,
            "summary": summary,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except GeminiSummaryError as exc:
        raise HTTPException(
            status_code=502,
            detail="Medical history summarisation failed.",
        ) from exc


@router.post(
    "/detect-alerts",
    summary="Detect indicators in synthetic laboratory data",
)
async def detect_alerts(
    request: SyntheticAlertRequest,
    current_user: Any = Depends(get_current_user),
):
    require_role(current_user, "patient")

    observations = [
        item.model_dump(mode="json")
        for item in request.observations
    ]

    try:
        result = await run_in_threadpool(
            detect_synthetic_alerts,
            observations,
        )

        return {
            "status": "analysis_completed",
            "data_source": "synthetic_records",
            "saved_to_database": False,
            "data": result,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@router.post(
    "/assistant",
    summary="Answer questions about synthetic medical records",
)
async def healthcare_assistant(
    request: SyntheticAssistantRequest,
    current_user: Any = Depends(get_current_user),
):
    require_role(current_user, "patient")

    records = [
        record.model_dump(mode="json")
        for record in request.records
    ]

    try:
        result = await run_in_threadpool(
            answer_synthetic_question,
            request.question,
            records,
        )

        return {
            "status": "answer_generated",
            "data_source": "synthetic_records",
            "saved_to_database": False,
            "data": result,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except GeminiAssistantError as exc:
        raise HTTPException(
            status_code=502,
            detail="Healthcare assistant request failed.",
        ) from exc
