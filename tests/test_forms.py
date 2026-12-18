"""End-to-end form filling against local copies of Greenhouse/Lever-style forms."""
import pytest

from conftest import FIXTURES

pytest.importorskip("playwright")
from jobbot.apply import apply_to  # noqa: E402


def row(source, url, score=90):
    return {"source": source, "apply_url": url, "score": score, "title": "Data Analyst",
            "company": "acme", "key": f"{source}:acme:1"}


def gh_page(tmp_path, extra=""):
    html = (FIXTURES / "greenhouse_form.html").read_text().replace("{{EXTRA}}", extra)
    p = tmp_path / "gh.html"
    p.write_text(html)
    return p.as_uri()


def test_greenhouse_auto_submits_when_complete(cfg, tmp_path):
    cfg["mode"] = "auto"
    out = apply_to(row("greenhouse", gh_page(tmp_path)), cfg, None)
    assert out.status == "applied", out.note
    assert {"first name", "email", "resume"} <= set(out.fill.filled)
    assert any("authorized" in f for f in out.fill.filled)
    assert any("Gender" in f for f in out.fill.filled)


def test_greenhouse_unknown_required_question_hands_over(cfg, tmp_path):
    cfg["mode"] = "auto"
    extra = '<label for="question_9">Why do you want to work here?*</label><textarea id="question_9" required></textarea>'
    out = apply_to(row("greenhouse", gh_page(tmp_path, extra)), cfg, None)
    assert out.status == "needs_manual"
    assert "Why do you want to work here" in out.note


def test_captcha_blocks_auto_submit(cfg, tmp_path):
    cfg["mode"] = "auto"
    extra = '<div class="g-recaptcha" data-sitekey="x" style="width:300px;height:80px">captcha</div>'
    out = apply_to(row("greenhouse", gh_page(tmp_path, extra)), cfg, None)
    assert out.status == "needs_manual" and "CAPTCHA" in out.note


def test_low_score_not_auto_submitted(cfg, tmp_path):
    cfg["mode"] = "auto"
    out = apply_to(row("greenhouse", gh_page(tmp_path), score=65), cfg, None)
    assert out.status == "needs_manual" and "below" in out.note


def test_review_mode_waits_for_human(cfg, tmp_path):
    import os
    if not os.environ.get("DISPLAY") and os.name != "nt":
        pytest.skip("review mode opens a visible browser; no display here")
    cfg["mode"] = "review"
    out = apply_to(row("greenhouse", gh_page(tmp_path)), cfg, None, ask=lambda _: "y")
    assert out.status == "applied" and out.note == "submitted by you after review"


def test_lever_fills_builtins_and_flags_free_text(cfg, tmp_path):
    cfg["mode"] = "auto"
    p = tmp_path / "lever.html"
    p.write_text((FIXTURES / "lever_form.html").read_text())
    out = apply_to(row("lever", p.as_uri()), cfg, None)
    assert {"resume", "name", "email", "LinkedIn"} <= set(out.fill.filled)
    assert any("authorized" in f for f in out.fill.filled)
    assert out.status == "needs_manual"
    assert any("SQL project" in q for q in out.fill.unanswered_required)


def test_lever_complete_form_submits(cfg, tmp_path):
    cfg["mode"] = "auto"
    cfg["answers"].append({"match": "favourite SQL project", "answer": "Sales dashboard in Power BI"})
    p = tmp_path / "lever.html"
    p.write_text((FIXTURES / "lever_form.html").read_text())
    out = apply_to(row("lever", p.as_uri()), cfg, None)
    assert out.status == "applied", out.note


def ashby_page(tmp_path, extra=""):
    p = tmp_path / "ashby.html"
    p.write_text((FIXTURES / "ashby_form.html").read_text().replace("{{EXTRA}}", extra))
    return p.as_uri()


def test_ashby_complete_form_submits(cfg, tmp_path):
    cfg["mode"] = "auto"
    out = apply_to(row("ashby", ashby_page(tmp_path)), cfg, None)
    assert out.status == "applied", (out.note, out.fill)
    filled = " ".join(out.fill.filled)
    for part in ("resume", "name", "email", "Phone", "Location", "LinkedIn", "authorized", "sponorship"):
        assert part in filled, part


def test_ashby_required_free_text_hands_over(cfg, tmp_path):
    cfg["mode"] = "auto"
    extra = ('<div class="ashby-application-form-field-entry" data-field-path="q9">'
             '<label class="_required_x ashby-application-form-question-title" for="q9">'
             'Why Cohere?</label><textarea id="q9"></textarea></div>')
    out = apply_to(row("ashby", ashby_page(tmp_path, extra)), cfg, None)
    assert out.status == "needs_manual"
    assert "Why Cohere?" in out.fill.unanswered_required


def page_from(tmp_path, name, extra=""):
    p = tmp_path / f"{name}.html"
    p.write_text((FIXTURES / f"{name}_form.html").read_text().replace("{{EXTRA}}", extra))
    return p.as_uri()


def test_workable_complete_form_submits(cfg, tmp_path):
    cfg["mode"] = "auto"
    out = apply_to(row("workable", page_from(tmp_path, "workable")), cfg, None)
    assert out.status == "applied", (out.note, out.fill)
    filled = " ".join(out.fill.filled)
    for part in ("first name", "last name", "email", "phone", "resume", "location",
                 "LinkedIn", "authorized", "sponsorship"):
        assert part in filled, part


def test_workable_unknown_required_question_hands_over(cfg, tmp_path):
    cfg["mode"] = "auto"
    extra = ('<label for="QA_2001"><span>Describe a dashboard you built</span><span>*</span></label>'
             '<textarea id="QA_2001" required></textarea>')
    out = apply_to(row("workable", page_from(tmp_path, "workable", extra)), cfg, None)
    assert out.status == "needs_manual"
    assert any("Describe a dashboard" in q for q in out.fill.unanswered_required)


def test_smartrecruiters_fills_step_one_but_never_auto_submits(cfg, tmp_path):
    cfg["mode"] = "auto"
    out = apply_to(row("smartrecruiters", page_from(tmp_path, "smartrecruiters")), cfg, None)
    assert out.fill.complete, out.fill
    assert {"first name", "last name", "email", "confirm email", "phone", "LinkedIn",
            "resume"} <= set(out.fill.filled)
    assert out.status == "needs_manual" and "never auto-submits" in out.note


def test_workday_opens_browser_instead_of_filling(cfg, monkeypatch):
    import webbrowser
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    out = apply_to(row("workday", "https://acme.wd3.myworkdayjobs.com/Careers/job/x/apply"), cfg, None)
    assert out.status == "needs_manual" and "account" in out.note and opened
