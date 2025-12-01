# app/api/routes/report.py
from fastapi import APIRouter, File, UploadFile, Form, HTTPException
from fastapi.responses import JSONResponse
from app.schemas.report import ReportResponse
from app.core.config import settings
from app.services.transcription import transcribe_audio
from app.services.summarization import summarize_structured
from app.services.postprocess import clean_text, export_artifacts
from app.services.diarization import diarize_with_hf  # ok if you have HF token

router = APIRouter()

ACCEPTED_CT = {
    "audio/mpeg", "audio/wav", "audio/x-wav", "audio/mp4",
    "audio/aac", "audio/m4a", "audio/x-m4a",
}

@router.post("/report", response_model=ReportResponse)
async def create_report(
    audio: UploadFile = File(..., description="Audio file (mp3/wav/m4a)"),
    language: str = Form("auto"),
    stt_model: str = Form("whisper-1"),      # or "gpt-4o-transcribe"
    do_diarize: bool = Form(False),          # <-- replace old 'diarize'
):
    if audio.content_type not in ACCEPTED_CT:
        raise HTTPException(400, f"Unsupported content-type: {audio.content_type}")

    # 1) Transcribe (your transcribe_audio returns a dict)
    asr = await transcribe_audio(file=audio, model=stt_model,
                                 language=None if language == "auto" else language)
    transcript_text = asr.get("text", "") or ""
    detected_lang = asr.get("language") or language
    segments = asr.get("segments")

    # 2) Optional diarization via HF
    diarization = None
    if do_diarize and settings.huggingface_token:
        try:
            diarization = await diarize_with_hf(audio, token=settings.huggingface_token)
        except Exception as e:
            diarization = {"error": str(e)}

    # If diarization present, prepend simple speaker timeline header
    if isinstance(diarization, dict) and "segments" in diarization:
        header = "\n".join(
            f"[{s.get('speaker','SPK')}] [{float(s.get('start',0)):.2f}-{float(s.get('end',0)):.2f}]"
            for s in diarization["segments"]
        )
        transcript_text = f"{header}\n\n{transcript_text}"

    # 3) Clean + 4) Summarize
    transcript_clean = clean_text(transcript_text)
    summary = summarize_structured(transcript_clean)

    # 5) Export artifacts (md/pdf)
    artifacts = export_artifacts(
        transcript=transcript_clean,
        summary=summary,
        storage_dir=settings.report_storage,  # unified setting
    )

    payload = {
        "provider": "openai",
        "language": detected_lang,
        "transcript": transcript_clean,
        "segments": segments,      # keep None or the list you return from ASR
        "summary": summary,
        "artifacts": artifacts,
    }
    return JSONResponse(content=payload)
