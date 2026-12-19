from google import genai

from app.core.config import settings


MODEL_NAME = "gemini-3.5-flash-lite"


def get_gemini_client():
    api_key = settings.gemini_api_key

    if api_key is None or not api_key.get_secret_value():
        raise RuntimeError(
            "Gemini API key is not configured. "
            "Set GEMINI_API_KEY in backend/.env."
        )

    return genai.Client(
        api_key=api_key.get_secret_value()
    )
