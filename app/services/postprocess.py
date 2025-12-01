# app/services/postprocess.py
from __future__ import annotations
import os, re, textwrap
from pathlib import Path
from typing import Dict, Any, List, Union
from datetime import datetime

from fpdf import FPDF
from app.core.config import settings

def clean_text(s: str) -> str:
    if not s:
        return ""
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()

def _md_list(title: str, items: Union[List[str], List[Dict[str, Any]]]) -> str:
    out = [f"## {title}"]
    if not items:
        out.append("- None.")
        return "\n".join(out)
    for item in items:
        if isinstance(item, dict):
            owner = item.get("owner") or item.get("assignee") or "Unassigned"
            task = item.get("action") or item.get("task") or ""
            due  = item.get("due")
            bullet = f"- **{owner}**: {task}" + (f" — due {due}" if due else "")
            out.append(bullet)
        else:
            out.append(f"- {item}")
    return "\n".join(out)

def export_artifacts(
    transcript: str,
    summary: Dict[str, Any],
    storage_dir: str | None = None,
) -> Dict[str, str]:
    # Resolve storage
    storage = Path(
        storage_dir
        or os.getenv("REPORT_STORAGE")
        or getattr(settings, "report_storage", "./storage")
    )
    storage.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"report_{stamp}"
    md_path = storage / f"{base}.md"
    pdf_path = storage / f"{base}.pdf"

    # Build Markdown content
    topics    = summary.get("topics")    or []
    decisions = summary.get("decisions") or []
    actions   = summary.get("actions")   or []

    md_lines = [
        f"# Meeting Report ({stamp})",
        "",
        "## Transcript",
        transcript or "(empty)",
        "",
        "## Summary",
        "### Topics",
    ]
    md_lines += ([f"- {t}" for t in topics] if topics else ["- None."])
    md_lines += ["", "### Decisions"]
    md_lines += ([f"- {d}" for d in decisions] if decisions else ["- None."])
    md_lines += ["", "### Actions"]
    if actions:
        for a in actions:
            if isinstance(a, dict):
                owner = a.get("owner") or a.get("assignee") or "Unassigned"
                task  = a.get("action") or a.get("task") or "—"
                due   = a.get("due")
                md_lines.append(f"- **{owner}**: {task}" + (f" (due: {due})" if due else ""))
            else:
                md_lines.append(f"- {a}")
    else:
        md_lines.append("- None.")

    md_content = "\n".join(md_lines)
    md_path.write_text(md_content, encoding="utf-8")

    # --- PDF (robust) ---
    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()

    # Use a Unicode TTF if available (recommended inside Docker)
    font_path = os.getenv("PDF_FONT_TTF", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    try:
        if Path(font_path).exists():
            pdf.add_font("DejaVu", "", font_path, uni=True)
            pdf.set_font("DejaVu", size=11)
        else:
            pdf.set_font("Arial", size=11)  # Latin-1 only
    except Exception:
        pdf.set_font("Arial", size=11)

    max_w = pdf.w - pdf.l_margin - pdf.r_margin

    for raw in md_content.splitlines():
        # Normalize & avoid zero-width chars that can trip width calc
        line = raw.replace("\t", "    ").replace("\u200b", "")
        if not line.strip():
            pdf.ln(6)
            continue

        # Hard-wrap to avoid ultra-long tokens breaking MultiCell
        # Tune width ~ 110–140 chars depending on font size/page width
        for chunk in textwrap.wrap(
            line, width=120, break_long_words=True, break_on_hyphens=True
        ) or [" "]:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(max_w, 6, txt=chunk)

    pdf.output(str(pdf_path))
    return {"markdown": str(md_path), "pdf": str(pdf_path)}
