"""Fill a Lever application form (jobs.lever.co/<company>/<id>/apply)."""
from __future__ import annotations

from pathlib import Path

from .common import FillResult, captcha_present, fill_if_present, fill_lever_questions

SUBMIT = "#btn-submit, button[type=submit]:has-text('Submit')"


def fill(page, cfg: dict, cover_letter_path: str | None) -> FillResult:
    prof = cfg["profile"]
    r = FillResult()
    page.wait_for_selector("input[name=name], input[name=email]", timeout=20000)

    resume = page.locator("input[type=file][name=resume]")
    if resume.count():
        resume.first.set_input_files(prof["resume_pdf"])
        r.filled.append("resume")
        page.wait_for_timeout(2500)  # Lever parses the CV and may pre-fill fields
    else:
        r.unanswered_required.append("resume upload field not found")

    fill_if_present(page, "input[name=name]", f"{prof['first_name']} {prof['last_name']}", r, "name")
    fill_if_present(page, "input[name=email]", prof["email"], r, "email")
    fill_if_present(page, "input[name=phone]", prof.get("phone"), r, "phone")
    fill_if_present(page, "input[name=location]", prof.get("location"), r, "location")
    fill_if_present(page, "input[name=org]", prof.get("current_company"), r, "current company")
    fill_if_present(page, "input[name='urls[LinkedIn]']", prof.get("linkedin"), r, "LinkedIn")
    fill_if_present(page, "input[name='urls[GitHub]']", prof.get("github"), r, "GitHub")
    fill_if_present(page, "input[name='urls[Portfolio]']", prof.get("portfolio"), r, "portfolio")

    if cover_letter_path:
        fill_if_present(page, "textarea[name=comments]",
                        Path(cover_letter_path).read_text(encoding="utf-8"), r, "cover letter")

    fill_lever_questions(page, cfg["answers"], r)
    r.captcha = captcha_present(page)
    return r
