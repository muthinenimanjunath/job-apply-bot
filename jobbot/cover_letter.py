"""Optional AI cover letters, with a fact check against your CV.

Needs `pip install anthropic` and the ANTHROPIC_API_KEY environment variable.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

PROMPT = """Write a cover letter for the job below, using ONLY facts from the candidate's CV.

Rules:
- Do not invent employers, projects, tools, numbers, dates, or results. If the CV doesn't say it, leave it out.
- If the CV lacks a skill the job asks for, don't claim it. You may mention willingness to learn once.
- 200-280 words, plain text, no placeholders like [Company]. Address it to "Hiring Team".
- Sound like a real person: specific, direct, no clichés ("I am thrilled", "passionate", "dynamic").
- Sign off with: {name}

<cv>
{cv}
</cv>

<job company="{company}" title="{title}">
{description}
</job>"""


def load_resume_text(cfg: dict) -> str:
    """Plain-text CV for scoring and cover letters: resume_text (.txt/.md) if given, else the PDF."""
    path = cfg.get("resume_text") or cfg["profile"]["resume_pdf"]
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return "\n".join(page.extract_text() or "" for page in PdfReader(str(p)).pages)
    return p.read_text(encoding="utf-8")


def unsupported_numbers(letter: str, cv: str) -> list[str]:
    """Numbers/percentages in the letter that never appear in the CV: likely invented."""
    cv_nums = set(re.findall(r"\d[\d,.]*%?", cv))
    found = re.findall(r"\d[\d,.]*%?", letter)
    return sorted({n.rstrip(".,") for n in found} - {n.rstrip(".,") for n in cv_nums})


def generate(job: dict, cv: str, cfg: dict) -> tuple[str, list[str]]:
    """Returns (letter, warnings)."""
    import anthropic  # imported lazily so the rest works without it

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("Set the ANTHROPIC_API_KEY environment variable to use cover letters.")
    prof = cfg["profile"]
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=cfg["cover_letter"]["model"],
        max_tokens=1000,
        messages=[{"role": "user", "content": PROMPT.format(
            name=f"{prof['first_name']} {prof['last_name']}",
            cv=cv[:15000],
            company=job["company"], title=job["title"],
            description=(job["description"] or "")[:8000],
        )}],
    )
    letter = "".join(b.text for b in msg.content if b.type == "text").strip()
    warnings = []
    bad = unsupported_numbers(letter, cv)
    if bad:
        warnings.append(f"numbers not found in your CV: {', '.join(bad)}. Check before sending")
    return letter, warnings


def save(letter: str, job: dict, out_dir: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9 _-]+", "", f"{job['company']} {job['title']}")[:80].strip()
    path = Path(out_dir) / "cover_letters" / f"{safe}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(letter, encoding="utf-8")
    return path
