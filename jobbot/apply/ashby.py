"""Fill an Ashby application form (jobs.ashbyhq.com/<company>/<id>/application).

Ashby builds forms from `div.ashby-application-form-field-entry` blocks. Each block has a
`label.ashby-application-form-question-title` whose CSS class contains `_required` when the
question is required (there's no asterisk in the text). Yes/No questions are buttons, not inputs.
"""
from __future__ import annotations

import re

from .common import FillResult, captcha_present, find_answer, is_empty, set_control

SUBMIT = "button:has-text('Submit Application')"
SKIP_PATHS = {"_systemfield_name", "_systemfield_email", "_systemfield_resume"}


def fill(page, cfg: dict, cover_letter_path: str | None) -> FillResult:
    prof = cfg["profile"]
    r = FillResult()
    page.wait_for_selector(".ashby-application-form-field-entry", timeout=20000)

    resume = page.locator("input[type=file]#_systemfield_resume")
    if resume.count():
        resume.set_input_files(prof["resume_pdf"])
        r.filled.append("resume")
        page.wait_for_timeout(3000)  # Ashby may parse the CV and pre-fill fields
    else:
        r.unanswered_required.append("resume upload field not found")

    for sel, value, name in (("#_systemfield_name", f"{prof['first_name']} {prof['last_name']}", "name"),
                             ("#_systemfield_email", prof["email"], "email")):
        loc = page.locator(sel)
        if loc.count() and is_empty(loc.first):
            loc.first.fill(value)
            r.filled.append(name)

    entries = page.locator(".ashby-application-form-field-entry")
    for i in range(entries.count()):
        entry = entries.nth(i)
        path = entry.get_attribute("data-field-path") or ""
        if path in SKIP_PATHS or not entry.is_visible():
            continue
        label = entry.locator(".ashby-application-form-question-title").first
        if not label.count():
            continue
        text = " ".join(label.inner_text().split())
        required = "_required" in (label.get_attribute("class") or "")
        try:
            _fill_entry(page, entry, path, text, required, cfg, cover_letter_path, r)
        except Exception as exc:
            r.errors.append(f"{text[:90]}: {exc}")

    r.captcha = captcha_present(page)
    return r


def _profile_answer(path: str, text: str, prof: dict) -> str | None:
    t = text.lower()
    if path == "_systemfield_location" or re.search(r"^(current )?location$|where are you (based|located)", t):
        return prof.get("location")
    if "phone" in t:
        return prof.get("phone")
    if "linkedin" in t:
        return prof.get("linkedin")
    if "github" in t:
        return prof.get("github")
    if re.search(r"portfolio|website", t):
        return prof.get("portfolio") or prof.get("github")
    return None


def _fill_entry(page, entry, path, text, required, cfg, cover_letter_path, r: FillResult) -> None:
    short = text[:90]

    # File questions: only cover letters are handled
    file_input = entry.locator("input[type=file]")
    if file_input.count():
        if cover_letter_path and "cover" in text.lower():
            file_input.first.set_input_files(cover_letter_path)
            r.filled.append(short)
        elif required:
            r.unanswered_required.append(short)
        return

    answer = _profile_answer(path, text, cfg["profile"]) or find_answer(text, cfg["answers"])

    # Yes/No questions rendered as buttons
    buttons = entry.locator("button.ashby-application-form-boolean-option, "
                            "button:text-is('Yes'), button:text-is('No')")
    if buttons.count() >= 2:
        if answer is None:
            (r.unanswered_required if required else r.unanswered_optional).append(short)
            return
        btn = entry.locator(f"button:text-is('{answer.strip().capitalize()}')")
        if btn.count():
            btn.first.click()
            r.filled.append(short)
        elif required:
            r.unanswered_required.append(f"{short} (answer '{answer}' isn't Yes/No)")
        return

    control = entry.locator("input:not([type=hidden]):not([type=file]), textarea, select")
    if not control.count():
        return
    control = control.first
    if (control.get_attribute("type") or "") in ("radio", "checkbox"):
        if entry.locator("input:checked").count():
            return
    elif not is_empty(control):
        return  # already filled (e.g. by Ashby's CV parser)

    if answer is None:
        (r.unanswered_required if required else r.unanswered_optional).append(short)
        return
    if (control.get_attribute("role") or "") == "combobox":
        ok = _pick_location(page, control, answer)
    else:
        ok = set_control(page, control, answer)
    if ok:
        r.filled.append(short)
    elif required:
        r.unanswered_required.append(f"{short} (couldn't match answer '{answer}')")


def _pick_location(page, control, answer: str) -> bool:
    """Type the city into Ashby's location autocomplete and pick the suggestion that contains it."""
    city = answer.split(",")[0].strip()
    control.click()
    control.fill(city)
    page.wait_for_timeout(1500)
    options = page.get_by_role("option")
    for i in range(options.count()):
        opt = options.nth(i)
        if city.lower() in opt.inner_text().lower():
            opt.click()
            return True
    return False
