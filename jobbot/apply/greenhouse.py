"""Fill a Greenhouse-hosted application form (job-boards.greenhouse.io)."""
from __future__ import annotations

from .common import FillResult, captcha_present, fill_if_present, fill_labelled_questions

BUILTIN_IDS = {"first_name", "last_name", "email", "phone", "resume", "cover_letter",
               "preferred_name", "country"}
SUBMIT = "button[type=submit]:has-text('Submit'), input[type=submit], #submit_app"


def fill(page, cfg: dict, cover_letter_path: str | None) -> FillResult:
    prof = cfg["profile"]
    r = FillResult()
    page.wait_for_selector("#first_name, form#application-form, form", timeout=20000)

    fill_if_present(page, "#first_name", prof["first_name"], r, "first name")
    fill_if_present(page, "#last_name", prof["last_name"], r, "last name")
    fill_if_present(page, "#email", prof["email"], r, "email")
    fill_if_present(page, "#phone", prof.get("phone"), r, "phone")

    resume = page.locator("input[type=file]#resume, input[type=file][name*='resume' i], "
                          "#resume_fieldset input[type=file]")
    if resume.count():
        resume.first.set_input_files(prof["resume_pdf"])
        r.filled.append("resume")
    else:
        r.unanswered_required.append("resume upload field not found")

    if cover_letter_path:
        cl = page.locator("input[type=file]#cover_letter, input[type=file][name*='cover' i], "
                          "#cover_letter_fieldset input[type=file]")
        if cl.count():
            cl.first.set_input_files(cover_letter_path)
            r.filled.append("cover letter")

    fill_labelled_questions(page, cfg["answers"], BUILTIN_IDS, r)
    r.captcha = captcha_present(page)
    return r
