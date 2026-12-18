"""Fill a SmartRecruiters application (jobs.smartrecruiters.com/oneclick-ui/...).

SmartRecruiters forms have several steps (your details, then screening questions). The bot fills
the first step by label and always hands the form to you: it never auto-submits here, because
the later steps can't be checked before they appear.
"""
from __future__ import annotations

from .common import FillResult, captcha_present
from .generic import fill_form

SUBMIT = "button[data-test='never-auto-submit']"  # deliberately matches nothing; see docstring
READY = "input, spl-input, oc-input"
REVIEW_ONLY = True


def fill(page, cfg: dict, cover_letter_path: str | None) -> FillResult:
    # Posting pages show the ad first, with an "I'm interested" / "Apply" button.
    page.wait_for_load_state("domcontentloaded")
    if not page.locator("input[type=email], input[type=file]").count():
        btn = page.locator("a:has-text(\"I'm interested\"), button:has-text(\"I'm interested\"), "
                           "a:has-text('Apply now'), button:has-text('Apply now')")
        if btn.count():
            btn.first.click()
    r = fill_form(page, cfg, cover_letter_path, READY)
    r.captcha = captcha_present(page)
    return r
