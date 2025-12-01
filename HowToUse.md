# Meeting Notes API (FastAPI)

**One-endpoint service** that:
- **Transcribes** meeting audio (OpenAI Whisper via API).
- *(Optional)* **Diarizes** speakers when a Hugging Face token is provided.
- **Generates structured meeting notes**: `topics`, `decisions`, `actions`.
- **Exports artifacts** (.md and .pdf) into a configurable `storage/` folder.

Swagger UI: **`/api/docs`**  
OpenAPI JSON: **`/api/openapi.json`**

---

## Features

### Thématique 1 — Transcription automatique
- Convert audio files to text (`.mp3`, `.wav`, `.m4a`, `.aac`, `.mp4`).
- Optional **speaker diarization** (if `HUGGINGFACE_TOKEN` is set and you send `diarize=true`).
- Transcription in the **original language** or forced via `language` parameter.

### Thématique 2 — Génération de notes de réunion
- Summarization into three sections:
  - `topics` (bullet titles)
  - `decisions` (short, finalized commitments)
  - `actions` (who/what/when; falls back to “Unassigned”/no due date if unknown)
- Artifacts written to disk:
  - Markdown: `storage/report_YYYYMMDD_HHMMSS.md`
  - PDF: `storage/report_YYYYMMDD_HHMMSS.pdf`

---

## API Overview

### `POST /api/report`
Multipart form:

- `audio` (**file**, required): meeting audio (`mp3`, `wav`, `m4a`, `aac`, `mp4`)
- `provider` (form, default: `openai`): currently only `openai` supported
- `stt_model` (form, default: `gpt-4o-transcribe`): OpenAI STT model
- `language` (form, default: `auto`): e.g., `en`, `fr`, or `auto`
- `diarize` (form, default: `false`): set `true` to enable speaker diarization (requires `HUGGINGFACE_TOKEN`)

**Response (example):**
```json
{
  "provider": "openai",
  "language": "en",
  "transcript": "Hello, hello... ",
  "segments": null,
  "summary": {
    "topics": ["Introductions", "Roadmap alignment"],
    "decisions": ["Proceed with phase-1 PoC in January"],
    "actions": [
      {"owner":"Alice","action":"Share PoC timeline","due":"2025-01-10"},
      {"owner":"Unassigned","action":"Book weekly sync","due": null}
    ]
  },
  "artifacts": {
    "markdown": "/app/storage/report_20250101_101500.md",
    "pdf": "/app/storage/report_20250101_101500.pdf"
  }
}
```

**cURL example:**
```bash
curl -X POST "http://localhost:8000/api/report"   -F "audio=@sample.wav"   -F "provider=openai"   -F "stt_model=gpt-4o-transcribe"   -F "language=auto"   -F "diarize=false"
```

---

## Configuration (Environment)

| Variable             | Default             | Notes |
|---------------------|---------------------|------|
| `OPENAI_API_KEY`    | —                   | **Required** to use OpenAI transcription. |
| `HUGGINGFACE_TOKEN` | —                   | Optional. Needed if you set `diarize=true`. |
| `REPORT_STORAGE`    | `./storage`         | Where `.md` and `.pdf` files will be saved. |
| `SUMMARY_MODEL`     | `gpt-4o-mini`       | Model for summarization. |
| `SUMMARY_LANG`      | `auto`              | Target language for notes; usually keep `auto`. |
| `CORS_ORIGINS`      | `*`                 | Comma list or JSON array for allowed origins. |
| `MAX_MB`            | `50`                | Max upload size (MB). |
| `MAX_MIN`           | `120`               | Max audio duration (minutes). |
| `PDF_FONT_TTF`      | `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf` | Unicode font for robust PDF export. |

**Optional DB** (`sqlite` by default; not required for `/api/report`):
- `DB_ENGINE` (e.g., `sqlite` or `postgresql`)
- `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`

> The `/api/report` endpoint works without any database. Migrations are included for the template completeness but are not necessary for this feature.

---

## Quickstart (Local)

```bash
# 1) Create and fill your .env
cat > .env << 'EOF'
OPENAI_API_KEY=sk-your-key-here
REPORT_STORAGE=./storage
SUMMARY_MODEL=gpt-4o-mini
SUMMARY_LANG=auto
CORS_ORIGINS=*
# Optional diarization:
# HUGGINGFACE_TOKEN=hf_your_token
EOF

# 2) Install deps (Python 3.11+)
python -m venv .venv
source .venv/bin/activate    # (Windows: .venv\Scripts ctivate)
pip install --upgrade pip
pip install -r requirements.txt

# 3) Run
uvicorn main:app --host 0.0.0.0 --port 8000
# Swagger: http://localhost:8000/api/docs
```

---

## Docker

### Build (3 supported approaches)

**A) Pass key at `docker run` time (recommended):**
```bash
docker build -t meeting-notes-api:latest .
docker run --rm -p 8000:8000   -e OPENAI_API_KEY=sk-your-key   -e REPORT_STORAGE=/app/storage   meeting-notes-api:latest
```

**B) Use an env file (no key in shell history):**
```bash
cat > .env << 'EOF'
OPENAI_API_KEY=sk-your-key
REPORT_STORAGE=/app/storage
# HUGGINGFACE_TOKEN=hf_your_token
EOF

docker run --rm -p 8000:8000 --env-file .env meeting-notes-api:latest
```

**C) Bake the key at build time (least recommended):**
```bash
docker build --build-arg OPENAI_API_KEY=sk-your-key -t meeting-notes-api:latest .
docker run --rm -p 8000:8000 meeting-notes-api:latest
```

> The image installs a Unicode font (DejaVu Sans) and sets `PDF_FONT_TTF` so PDFs won’t crash on long tokens or non-ASCII characters.

---

## Troubleshooting

- **`401/429` or `ASR providers failed: openai: The api_key...`**  
  Ensure `OPENAI_API_KEY` is set (env or `.env` or docker `-e`/`--env-file`) and the key has quota.

- **PDF crash: `FPDFException: Not enough horizontal space...`**  
  Already handled with hard wrapping + Unicode font. If you use a custom base image, ensure a TTF is installed and `PDF_FONT_TTF` points to it.

- **CORS issues**  
  Set `CORS_ORIGINS` to a comma list or JSON array, e.g.  
  `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`  
  or  
  `CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]`.

- **Diarization not visible in Swagger**  
  The `diarize` form field appears on `POST /api/report`. To get diarized output, set `diarize=true` and provide `HUGGINGFACE_TOKEN` in env. If `diarize=false` or no token, diarization is skipped.

---

## How this version maps into the template

- **Endpoint**: `app/api/routes/report.py` implements `POST /api/report`.
- **Services**:
  - `app/services/transcription.py` — OpenAI Whisper transcription.
  - `app/services/summarization.py` — Structured summarization into topics/decisions/actions.
  - `app/services/diarization.py` — Optional Hugging Face diarization (used when `diarize=true`).
  - `app/services/postprocess.py` — Cleaning + Markdown & PDF export to `REPORT_STORAGE`.
- **Config**: `app/core/config.py` centralizes env loading & sensible defaults (ignores unknown keys).
- **Docs**: auto via FastAPI’s OpenAPI schema at `/api/docs`.

This keeps the recruiter’s template intact while integrating the working logic from your local project.

---

## Perspectives & Next Steps (for the recruiter)

This is a solid **MVP**; here are realistic improvements we can deliver next:

1. **Streaming transcription (chunked/WS)** for near-real-time captions.
2. **Smarter diarization alignment** (merge diarization timecodes with word-level timestamps to produce fully **speaker-attributed transcripts**).
3. **Richer PDFs** (proper Markdown rendering, tables, headings, page numbers, logo, theme).
4. **Action item enrichment**:
   - Due-date extraction via NER
   - Owner mapping to emails from a directory
   - Export to Jira/Trello/Notion via webhooks.
5. **Long-audio handling**: automatic chunking + parallelization, duration-based gating, and resumable uploads.
6. **Multi-provider STT** (Deepgram/WhisperX) and **language detection** fallback.
7. **Persistence & audit**: store transcripts/summaries in DB, S3 storage for artifacts, signed download URLs.
8. **Security**: OAuth2/JWT for tenants, quota/rate limiting, and audit logs.
9. **Observability**: structured logging, Prometheus metrics, and request tracing.
10. **Front-end**: small React UI (drag-and-drop audio, live status, artifacts preview).

---
