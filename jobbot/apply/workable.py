"""Fill a Workable application form (apply.workable.com/<company>/j/<code>/apply/).

Workable forms are built from the employer's settings, so fields are found by their labels.
Workable's standard fields also carry a `data-ui` / `name` attribute (firstname, lastname,
email, phone, resume), which are tried first.
"""
from __future__ import annotations

from .common import FillResult, captcha_present, fill_if_present
from .generic import fill_form

SUBMIT = "button[data-ui='submit'], button[type=submit]:has-text('Submit')"
READY = "form input, form textarea"


def fill(page, cfg: dict, cover_letter_path: str | None) -> FillResult:
    prof = cfg["profile"]
    # Some Workable job pages open on the description with an "Apply" button first.
    page.wait_for_load_state("domcontentloaded")
    if not page.locator(READY).count():
        tab = page.locator("[data-ui='application-form-tab'], a:has-text('Application'), "
                           "button:has-text('Apply for this job')")
        if tab.count():
            tab.first.click()
    r = FillResult()
    page.wait_for_selector(READY, timeout=20000)
    for name, value, label in (("firstname", prof["first_name"], "first name"),
                               ("lastname", prof["last_name"], "last name"),
                               ("email", prof["email"], "email"),
                               ("phone", prof.get("phone"), "phone")):
        fill_if_present(page, f"input[name='{name}'], input[data-ui='{name}']", value, r, label)
    rest = fill_form(page, cfg, cover_letter_path, READY)
    r.filled += [f for f in rest.filled if f not in r.filled]
    r.unanswered_required += rest.unanswered_required
    r.unanswered_optional += rest.unanswered_optional
    r.errors += rest.errors
    r.captcha = captcha_present(page)
    return r
