"""Label-driven form filling for platforms without a fixed form layout (Workable, SmartRecruiters).

Instead of hard-coding element ids, it reads each field's visible label (Playwright's
get_by_label also looks inside web components) and fills the ones it recognises from your
profile. Everything else goes through your `answers` rules, like the other fillers.
"""
from __future__ import annotations

import re
from pathlib import Path

from .common import FillResult, fill_labelled_questions, is_empty, set_control

# (label regex, profile value builder, name shown in the report)
PROFILE_FIELDS = [
    (r"^\W*first name", lambda p: p["first_name"], "first name"),
    (r"^\W*(last name|surname|family name)", lambda p: p["last_name"], "last name"),
    (r"^\W*(full )?name\W*$", lambda p: f"{p['first_name']} {p['last_name']}", "name"),
    (r"^\W*(e-?mail)( address)?\W*$", lambda p: p["email"], "email"),
    (r"(confirm|re-?enter|repeat).*e-?mail", lambda p: p["email"], "confirm email"),
    (r"^\W*(phone|mobile|telephone)( number)?\W*$", lambda p: p.get("phone"), "phone"),
    (r"^\W*(location|city|current location|address)\W*$", lambda p: p.get("location"), "location"),
    (r"linkedin", lambda p: p.get("linkedin"), "LinkedIn"),
    (r"github", lambda p: p.get("github"), "GitHub"),
    (r"^\W*(website|portfolio|personal website)", lambda p: p.get("portfolio") or p.get("github"), "portfolio"),
    (r"current (company|employer)", lambda p: p.get("current_company"), "current company"),
]
_STRIP_REQ = re.compile(r"[*✱]|\(required\)|\(optional\)", re.I)


def _clean(label: str) -> str:
    return " ".join(_STRIP_REQ.sub(" ", label).split())


def fill_profile(page, prof: dict, result: FillResult) -> set[str]:
    """Fill name/email/phone/links by label. Returns ids of controls it handled."""
    handled: set[str] = set()
    labels = page.locator("label")
    for i in range(labels.count()):
        lab = labels.nth(i)
        try:
            if not lab.is_visible():
                continue
            raw = lab.inner_text()
            text = _clean(raw)
        except Exception:
            continue
        for pattern, value_of, name in PROFILE_FIELDS:
            if not re.search(pattern, text, re.I):
                continue
            value = value_of(prof)
            control = _control_for(page, lab)
            if control is None:
                break
            cid = control.get_attribute("id") or ""
            if cid:
                handled.add(cid)
            typ = (control.get_attribute("type") or "").lower()
            if typ in ("file", "radio", "checkbox") or not is_empty(control):
                break
            if not value:
                required = "*" in raw or control.get_attribute("required") is not None \
                    or control.get_attribute("aria-required") == "true"
                if required:
                    result.unanswered_required.append(f"{text[:80]} (add it to profile in config)")
                break
            try:
                if set_control(page, control, value):
                    result.filled.append(name)
            except Exception as exc:
                result.errors.append(f"{name}: {exc}")
            break
    return handled


def _control_for(page, lab):
    cid = lab.get_attribute("for")
    if cid:
        c = page.locator(f"[id='{cid}']")
        if c.count():
            return c.first
    inner = lab.locator("input, textarea, select")
    if inner.count():
        return inner.first
    return None


def upload_files(page, prof: dict, cover_letter_path: str | None, result: FillResult) -> None:
    inputs = page.locator("input[type=file]")
    resume_done = cover_done = False
    for i in range(inputs.count()):
        inp = inputs.nth(i)
        hint = " ".join(filter(None, [
            inp.get_attribute("name"), inp.get_attribute("id"), inp.get_attribute("data-ui"),
            inp.get_attribute("aria-label"), _nearby_text(inp)])).lower()
        if "cover" in hint:
            if cover_letter_path and not cover_done:
                inp.set_input_files(cover_letter_path)
                result.filled.append("cover letter")
                cover_done = True
        elif not resume_done and (re.search(r"resume|cv\b|curriculum", hint) or inputs.count() == 1):
            inp.set_input_files(prof["resume_pdf"])
            result.filled.append("resume")
            resume_done = True
            page.wait_for_timeout(3000)  # many ATSs parse the CV and pre-fill fields
    if not resume_done:
        result.unanswered_required.append("resume upload field not found")


def _nearby_text(inp) -> str:
    try:
        return inp.evaluate(
            "e => { const box = e.closest('[data-ui], fieldset, section, div'); "
            "return box ? box.innerText.slice(0, 200) : ''; }")
    except Exception:
        return ""


def fill_cover_letter_text(page, cover_letter_path: str | None, result: FillResult, handled: set[str]):
    if not cover_letter_path:
        return
    box = page.locator("textarea[name*='cover' i], textarea[id*='cover' i], textarea[data-ui*='cover' i]")
    if box.count() and is_empty(box.first):
        box.first.fill(Path(cover_letter_path).read_text(encoding="utf-8"))
        result.filled.append("cover letter")
        cid = box.first.get_attribute("id")
        if cid:
            handled.add(cid)


def fill_form(page, cfg: dict, cover_letter_path: str | None, ready_selector: str) -> FillResult:
    r = FillResult()
    page.wait_for_selector(ready_selector, timeout=20000)
    upload_files(page, cfg["profile"], cover_letter_path, r)
    handled = fill_profile(page, cfg["profile"], r)
    fill_cover_letter_text(page, cover_letter_path, r, handled)
    fill_labelled_questions(page, cfg["answers"], handled, r)
    return r
