# core/summary.py
from __future__ import annotations

import os, json, re
from typing import Any, Dict, Optional
from openai import OpenAI

SUMMARY_MODEL = os.getenv("SUMMARY_MODEL", "gpt-4o-mini")

PROMPT_SYSTEM = (
    "You produce meeting notes as STRICT JSON with keys exactly: "
    "topics: string[], decisions: string[], actions: {owner: string, action: string, due: string|null}[] . "
    "No prose outside JSON."
)

USER_TMPL = (
    "Output language: {out_lang}\n"
    "Transcript (with speakers):\n{transcript}\n\n"
    "Requirements:\n"
    "- Extract 3–7 topics max.\n"
    "- 'decisions' are factual commitments; if none, return ['No formal decisions.']\n"
    "- 'actions' must be actionable items; if unknown assignee or date, still include with "
    "  owner='Unassigned' and due=null.\n"
    "Return JSON ONLY with keys: topics, decisions, actions."
)

def _get_openai_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        try:
            from dotenv import load_dotenv
            load_dotenv()
            api_key = os.getenv("OPENAI_API_KEY")
        except Exception:
            pass
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    return OpenAI(api_key=api_key)

def _coerce_json(s: str) -> Dict[str, Any]:
    s = (s or "").strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.IGNORECASE | re.MULTILINE).strip()
    m = re.search(r"\{.*\}", s, flags=re.DOTALL)
    if m:
        s = m.group(0)
    return json.loads(s)

def _normalize_to_schema(payload: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"topics": [], "decisions": [], "actions": []}
    out["topics"] = [str(t).strip() for t in payload.get("topics", []) if str(t).strip()]
    out["decisions"] = [str(d).strip() for d in payload.get("decisions", []) if str(d).strip()]

    norm_actions = []
    for a in payload.get("actions", []) or []:
        if not isinstance(a, dict):
            continue
        owner = a.get("owner") or a.get("assignee") or a.get("who") or "Unassigned"
        action = a.get("action") or a.get("task") or a.get("todo") or "No action specified"
        due = a.get("due") or a.get("deadline")
        if not isinstance(due, (str, type(None))):
            due = None
        norm_actions.append({"owner": str(owner), "action": str(action), "due": due})

    if not norm_actions:
        norm_actions = [{"owner": "Unassigned", "action": "No actions identified.", "due": None}]

    if not out["topics"]:
        out["topics"] = ["General discussion"]
    if not out["decisions"]:
        out["decisions"] = ["No formal decisions."]

    out["actions"] = norm_actions
    return out

def summarize_structured(transcript_text: str, language: Optional[str] = None) -> Dict[str, Any]:
    out_lang = "original" if not language or language == "auto" else language
    try:
        client = _get_openai_client()
        messages = [
            {"role": "system", "content": PROMPT_SYSTEM},
            {"role": "user", "content": USER_TMPL.format(out_lang=out_lang, transcript=transcript_text[:12000])},
        ]
        resp = client.chat.completions.create(model=SUMMARY_MODEL, temperature=0.2, messages=messages)
        raw = (resp.choices[0].message.content or "").strip()
        data = _coerce_json(raw)
    except Exception:
        # Fallback emits schema-compliant keys
        data = {
            "topics": ["General discussion"],
            "decisions": ["No formal decisions."],
            "actions": [{"owner": "Unassigned", "action": "Follow up on meeting outcomes", "due": None}],
        }
    return _normalize_to_schema(data)
