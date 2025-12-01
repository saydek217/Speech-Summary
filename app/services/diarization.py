# app/services/diarization.py
from __future__ import annotations

import os
from typing import List, Dict, Optional, Union
from pathlib import Path
from contextlib import suppress

__all__ = ["diarize_with_hf"]

def _duration_seconds(path: Union[str, Path]) -> Optional[float]:
    """Best-effort duration fetch without adding heavy deps."""
    path = str(path)
    # Try soundfile if present
    with suppress(Exception):
        import soundfile as sf
        f = sf.SoundFile(path)
        return float(len(f) / f.samplerate)
    # Try wave (WAV only)
    with suppress(Exception):
        import wave
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate())
    return None  # unknown duration

def diarize_with_hf(
    audio_path: Union[str, Path],
    hf_token: Optional[str] = None,
    model_id: str = "pyannote/speaker-diarization-3.1",
    num_speakers: Optional[int] = None,
) -> List[Dict]:
    """
    Diarize an audio file with Hugging Face + pyannote.audio.

    Returns: list of segments dictionaries like:
      [{"start": 0.12, "end": 3.45, "speaker": "SPEAKER_00"}, ...]

    Fallback: if pyannote is not installed or no token, returns a single
    segment spanning the whole file with speaker 'SPEAKER_00'.
    """
    audio_path = str(audio_path)
    if not os.path.isfile(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    # Resolve token
    token = hf_token or os.getenv("HUGGINGFACE_TOKEN")

    try:
        from pyannote.audio import Pipeline  # type: ignore
    except Exception:
        # pyannote not available → single-speaker fallback
        dur = _duration_seconds(audio_path) or 0.0
        return [{
            "start": 0.0,
            "end": round(dur, 2),
            "speaker": "SPEAKER_00",
        }]

    if not token:
        # No token → single-speaker fallback
        dur = _duration_seconds(audio_path) or 0.0
        return [{
            "start": 0.0,
            "end": round(dur, 2),
            "speaker": "SPEAKER_00",
        }]

    # Build pipeline
    pipeline = Pipeline.from_pretrained(model_id, use_auth_token=token)

    # Optional constraint on number of speakers
    kwargs = {}
    if num_speakers is not None:
        kwargs["num_speakers"] = int(num_speakers)

    diarization = pipeline(audio_path, **kwargs)

    # Convert to simple list of dicts
    segments: List[Dict] = []
    for turn, _, speaker in diarization.itertracks(yield_label=True):
        segments.append({
            "start": round(float(turn.start or 0.0), 2),
            "end":   round(float(turn.end   or 0.0), 2),
            "speaker": str(speaker or "SPEAKER_00"),
        })

    # Ensure sorted / merged output
    segments.sort(key=lambda s: (s["start"], s["end"]))
    return segments
