import os
from typing import Optional, Dict, Any, Tuple
from tempfile import NamedTemporaryFile

from fastapi import UploadFile, HTTPException
from app.core.config import settings

# OpenAI SDK (v1+)
from openai import OpenAI, RateLimitError
try:
    from openai import APIStatusError  # present on newer clients
except Exception:  # pragma: no cover
    class APIStatusError(Exception): ...

# --------- Config ---------
OPENAI_MODEL_DEFAULT = os.getenv("OPENAI_WHISPER_MODEL", "whisper-1")


def _get_openai_api_key() -> Optional[str]:
    """Resolve API key from env or Settings."""
    return (
        os.getenv("OPENAI_API_KEY")
        or getattr(settings, "OPENAI_API_KEY", None)
        or getattr(settings, "openai_api_key", None)
    )


def _save_to_temp(upload: UploadFile) -> Tuple[str, str]:
    """Save UploadFile to a real tmp file. Returns (path, original_filename)."""
    original = upload.filename or "audio.wav"
    _, ext = os.path.splitext(original)
    with NamedTemporaryFile(delete=False, suffix=ext or ".wav") as f:
        data = upload.file.read()
        f.write(data)
        return f.name, original


def _openai_transcribe(
    local_path: str,
    filename: str,
    language: Optional[str],
    model_override: Optional[str]
) -> Dict[str, Any]:
    api_key = _get_openai_api_key()
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY is not set.")

    client = OpenAI(api_key=api_key)
    model_name = (model_override or OPENAI_MODEL_DEFAULT).strip()

    with open(local_path, "rb") as f:
        resp = client.audio.transcriptions.create(
            model=model_name,
            file=f,  # pass file handle directly
            language=None if (language in (None, "", "auto")) else language,
            response_format="json",
            temperature=0.0,
        )

    # `resp` is an object on recent SDKs; prefer attribute then dict fallback
    text = getattr(resp, "text", "") or (resp.get("text") if isinstance(resp, dict) else "")
    return {
        "text": (text or "").strip(),
        "segments": None,              # keep simple; switch to 'verbose_json' if you need segments
        "language": language or "auto"
    }


async def transcribe_audio(
    audio: Optional[UploadFile] = None,
    file: Optional[UploadFile] = None,
    audio_file: Optional[UploadFile] = None,
    model: Optional[str] = None,
    language: Optional[str] = None,
) -> Dict[str, Any]:
    """
    OpenAI-only transcription.
    Accepts any of: `audio`, `file`, or `audio_file` for route compatibility.
    """
    up = audio or file or audio_file
    if up is None:
        raise HTTPException(400, "Provide an UploadFile via `audio`, `file`, or `audio_file`.")

    local_path, fname = _save_to_temp(up)

    try:
        out = _openai_transcribe(local_path, fname, language, model)
        out["provider"] = "openai"
        out["audio_path"] = local_path  # keep for debugging; remove if you prefer cleanup
        return out

    except RateLimitError as e:
        raise HTTPException(429, f"OpenAI rate limit / quota: {e}") from e
    except APIStatusError as e:
        code = getattr(e, "status_code", 502)
        raise HTTPException(code, f"OpenAI API error: {e}") from e
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"OpenAI transcription failed: {e}") from e
