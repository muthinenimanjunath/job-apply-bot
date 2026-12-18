"""Open an application form, fill it, and either hand it to you or submit it."""
from __future__ import annotations

import webbrowser
from dataclasses import dataclass

from . import ashby, greenhouse, lever, smartrecruiters, workable
from .common import CONFIRM_TEXT, FillResult

FILLERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby,
           "workable": workable, "smartrecruiters": smartrecruiters}
MANUAL_REASONS = {
    "workday": "Workday applications need an account with each employer, so this one is yours. "
               "Opened it in your browser",
}


@dataclass
class Outcome:
    status: str   # applied | filled | needs_manual | skipped
    note: str
    fill: FillResult | None = None


def apply_to(job, cfg: dict, cover_letter_path: str | None, ask=input) -> Outcome:
    """`job` is a row from the tracker. `ask` is injectable for tests."""
    filler = FILLERS.get(job["source"])
    if filler is None:
        webbrowser.open(job["apply_url"])
        return Outcome("needs_manual", MANUAL_REASONS.get(
            job["source"], f"{job['source']} forms aren't auto-filled; opened in your browser"))

    from playwright.sync_api import sync_playwright

    auto = cfg["mode"] == "auto"
    headless = cfg.get("headless", False) and auto
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless, channel=cfg.get("browser_channel"))
        page = browser.new_page()
        page.set_default_timeout(15000)
        try:
            page.goto(job["apply_url"], wait_until="domcontentloaded", timeout=45000)
            result = filler.fill(page, cfg, cover_letter_path)
        except Exception as exc:
            browser.close()
            return Outcome("needs_manual", f"could not fill form: {exc}")

        _print_report(job, result)

        review_only = getattr(filler, "REVIEW_ONLY", False)
        if auto and not review_only and result.complete \
                and (job["score"] or 0) >= cfg["auto_submit_min_score"]:
            outcome = _submit(page, filler.SUBMIT, result)
            browser.close()
            return outcome

        # Review mode, or auto mode that can't safely submit: hand over to the human.
        why = _handover_reason(result, auto, job, cfg, review_only)
        if headless:
            browser.close()
            return Outcome("needs_manual", why, result)
        print(f"\n>> {why}")
        print(">> Check the form in the browser window, fix anything, and click Submit yourself.")
        answer = ask(">> Did you submit it? [y = submitted / n = skip / m = do it later]: ").strip().lower()
        browser.close()
        if answer.startswith("y"):
            return Outcome("applied", "submitted by you after review", result)
        if answer.startswith("m"):
            return Outcome("needs_manual", "saved for later", result)
        return Outcome("skipped", "skipped during review", result)


def _submit(page, selector: str, result: FillResult) -> Outcome:
    button = page.locator(selector).first
    if not button.count():
        return Outcome("needs_manual", "submit button not found", result)
    button.click()
    try:
        page.wait_for_function(
            "re => new RegExp(re, 'i').test(document.body.innerText)",
            arg=CONFIRM_TEXT.pattern, timeout=20000)
        return Outcome("applied", "auto-submitted; confirmation page seen", result)
    except Exception:
        return Outcome("needs_manual", "clicked Submit but saw no confirmation. Check your email "
                                       "or the posting before re-applying", result)


def _handover_reason(r: FillResult, auto: bool, job, cfg, review_only: bool = False) -> str:
    if r.captcha:
        return "A CAPTCHA/bot check is on this form. The bot never solves these, so it's yours to finish."
    if r.unanswered_required:
        return "Required questions the bot had no answer for: " + "; ".join(r.unanswered_required)
    if r.errors:
        return "Some fields errored: " + "; ".join(r.errors)
    if auto and review_only:
        return (f"{job['source']} forms have more steps after this one, so the bot never "
                "auto-submits them. Finish the remaining steps yourself.")
    if auto:
        return f"Score {job['score']} is below auto_submit_min_score ({cfg['auto_submit_min_score']})."
    return "Review mode: form is filled."


def _print_report(job, r: FillResult) -> None:
    print(f"\n=== {job['title']} @ {job['company']} (score {job['score']}) ===")
    print(f"Filled: {', '.join(r.filled) or 'nothing'}")
    if r.unanswered_required:
        print("Unanswered REQUIRED:")
        for q in r.unanswered_required:
            print(f"   - {q}")
    if r.unanswered_optional:
        print(f"Unanswered optional: {len(r.unanswered_optional)} (add rules to `answers` in config to cover them)")
    if r.captcha:
        print("CAPTCHA detected")
