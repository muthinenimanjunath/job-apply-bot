"""Shared Playwright helpers for filling application forms.

Design rules:
- Only fill a field when we have a confident answer (from your profile or your `answers` list).
- Never guess on required questions. Unanswered required fields mean the job goes to you.
- Never touch CAPTCHAs or bot checks. If one is present, the bot stops and hands over.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

CONFIRM_TEXT = re.compile(
    r"thank you for applying|thanks for applying|application (has been )?(submitted|received)|"
    r"we('ve| have) received your application|successfully submitted", re.I)

CAPTCHA_SELECTORS = [
    "iframe[src*='recaptcha']:visible", "iframe[src*='hcaptcha']:visible",
    "iframe[src*='challenges.cloudflare.com']:visible", "iframe[title*='challenge' i]:visible",
    "div.g-recaptcha:visible", "[data-sitekey]:visible",
]


@dataclass
class FillResult:
    filled: list[str] = field(default_factory=list)
    unanswered_required: list[str] = field(default_factory=list)
    unanswered_optional: list[str] = field(default_factory=list)
    captcha: bool = False
    errors: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return not self.unanswered_required and not self.captcha and not self.errors


def find_answer(question: str, answers: list[dict]) -> str | None:
    q = " ".join(question.split())
    for rule in answers:
        if re.search(rule["match"], q, re.I):
            return str(rule["answer"])
    return None


def captcha_present(page) -> bool:
    for sel in CAPTCHA_SELECTORS:
        try:
            if page.locator(sel).count() > 0:
                return True
        except Exception:
            continue
    return False


def is_empty(control) -> bool:
    try:
        tag = control.evaluate("e => e.tagName.toLowerCase()")
        typ = (control.get_attribute("type") or "").lower()
        if typ in ("radio", "checkbox"):
            return True  # handled as a group by set_control
        if tag == "select":
            return control.evaluate("e => !e.value")
        return not control.input_value()
    except Exception:
        return True


def set_control(page, control, answer: str) -> bool:
    """Put `answer` into whatever kind of control this is. Returns True on success."""
    tag = control.evaluate("e => e.tagName.toLowerCase()")
    typ = (control.get_attribute("type") or "text").lower()
    role = (control.get_attribute("role") or "").lower()

    if typ in ("password", "hidden", "file", "submit"):
        return False
    if tag == "select":
        options = control.locator("option").all_inner_texts()
        pick = _best_option(answer, options)
        if pick is None:
            return False
        control.select_option(label=pick)
        return True
    if typ in ("radio", "checkbox"):
        name = control.get_attribute("name")
        group = page.locator(f"input[name='{name}']") if name else control
        for i in range(group.count()):
            opt = group.nth(i)
            label = _label_for(page, opt) or opt.get_attribute("value") or ""
            if _same(answer, label):
                opt.check()
                return True
        if typ == "checkbox" and group.count() == 1 and answer.strip().lower() in ("yes", "true", "y"):
            control.check()
            return True
        return False
    if role == "combobox" or control.get_attribute("aria-autocomplete"):
        control.click()
        control.fill(answer)
        page.wait_for_timeout(700)
        option = page.get_by_role("option", name=re.compile(re.escape(answer), re.I)).first
        if option.count():
            option.click()
            return True
        control.press("Enter")
        return True
    control.fill(answer)
    return True


def _label_for(page, control) -> str:
    cid = control.get_attribute("id")
    if cid:
        lab = page.locator(f"label[for='{cid}']")
        if lab.count():
            return lab.first.inner_text().strip()
    try:
        return control.evaluate("e => (e.closest('label') || {}).innerText || ''").strip()
    except Exception:
        return ""


def _same(a: str, b: str) -> bool:
    a, b = a.strip().lower(), b.strip().lower()
    return a == b or (len(a) > 2 and a in b)


def _best_option(answer: str, options: list[str]) -> str | None:
    for o in options:
        if o.strip().lower() == answer.strip().lower():
            return o
    for o in options:
        if _same(answer, o):
            return o
    return None


def fill_labelled_questions(page, answers: list[dict], skip_ids: set[str], result: FillResult) -> None:
    """Fill every <label for=...> question we have an answer for (Greenhouse and most forms)."""
    labels = page.locator("label[for]")
    seen = set()
    for i in range(labels.count()):
        lab = labels.nth(i)
        cid = lab.get_attribute("for")
        if not cid or cid in skip_ids or cid in seen:
            continue
        seen.add(cid)
        control = page.locator(f"[id='{cid}']")
        if not control.count() or not control.first.is_visible():
            continue
        control = control.first
        if (control.get_attribute("type") or "").lower() in ("radio", "checkbox", "file"):
            continue  # option labels, handled by the fieldset pass below
        text = " ".join(lab.inner_text().split())
        required = "*" in text or control.get_attribute("aria-required") == "true" \
            or control.get_attribute("required") is not None
        _answer_one(page, control, text, required, answers, result)

    # Radio / checkbox groups: question text is in the <legend>
    sets = page.locator("fieldset:has(input[type=radio]), fieldset:has(input[type=checkbox])")
    for i in range(sets.count()):
        fs = sets.nth(i)
        legend = fs.locator("legend")
        if not legend.count() or not fs.is_visible():
            continue
        text = " ".join(legend.first.inner_text().split())
        control = fs.locator("input[type=radio], input[type=checkbox]").first
        if fs.locator("input:checked").count():
            continue
        required = "*" in text or control.get_attribute("required") is not None
        _answer_one(page, control, text, required, answers, result)


def fill_lever_questions(page, answers: list[dict], result: FillResult) -> None:
    """Lever's custom questions live in li.application-question blocks."""
    blocks = page.locator("li.application-question, div.application-question")
    for i in range(blocks.count()):
        block = blocks.nth(i)
        label = block.locator(".application-label, .text")
        text = " ".join((label.first.inner_text() if label.count() else block.inner_text()).split())
        control = block.locator("input:not([type=hidden]), textarea, select")
        if not control.count():
            continue
        control = control.first
        if (control.get_attribute("name") or "") in LEVER_BUILTIN:
            continue
        required = "✱" in text or "*" in text or control.get_attribute("required") is not None
        _answer_one(page, control, text, required, answers, result)


LEVER_BUILTIN = {"name", "email", "phone", "org", "location", "resume", "comments",
                 "urls[LinkedIn]", "urls[GitHub]", "urls[Portfolio]", "urls[Other]", "urls[Twitter]"}


def _answer_one(page, control, text, required, answers, result: FillResult) -> None:
    if not is_empty(control):
        return
    answer = find_answer(text, answers)
    short = text[:90]
    if answer is None:
        (result.unanswered_required if required else result.unanswered_optional).append(short)
        return
    try:
        if set_control(page, control, answer):
            result.filled.append(short)
        elif required:
            result.unanswered_required.append(f"{short} (couldn't match answer '{answer}')")
    except Exception as exc:
        result.errors.append(f"{short}: {exc}")


def fill_if_present(page, selector: str, value: str | None, result: FillResult, name: str) -> None:
    if not value:
        return
    loc = page.locator(selector)
    if loc.count() and loc.first.is_visible() and is_empty(loc.first):
        loc.first.fill(value)
        result.filled.append(name)
