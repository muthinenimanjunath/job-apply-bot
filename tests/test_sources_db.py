from jobbot import cover_letter
from jobbot.db import Tracker
from jobbot.sources import ashby, greenhouse, lever

GH = {"jobs": [{"id": 42, "title": "Data Analyst", "location": {"name": "Toronto"},
                "absolute_url": "https://acme.com/careers?gh_jid=42", "updated_at": "2026-12-01",
                "content": "&lt;p&gt;SQL &amp;amp; Python&lt;/p&gt;"}]}
LV = [{"id": "abc", "text": "BI Analyst", "categories": {"location": "Remote", "commitment": "Full-time"},
       "hostedUrl": "https://jobs.lever.co/acme/abc", "applyUrl": "https://jobs.lever.co/acme/abc/apply",
       "createdAt": 1764547200000, "descriptionPlain": "Tableau",
       "lists": [{"text": "Requirements", "content": "<li>SQL</li>"}], "workplaceType": "remote"}]
AS = {"jobs": [{"id": "x1", "title": "Analyst", "location": "Canada", "isRemote": True, "isListed": True,
                "jobUrl": "https://jobs.ashbyhq.com/acme/x1", "applyUrl": "https://jobs.ashbyhq.com/acme/x1/application",
                "descriptionPlain": "Excel", "publishedAt": "2026-12-01"},
               {"id": "x2", "title": "Hidden", "isListed": False}]}


def test_greenhouse_parse():
    [j] = greenhouse.parse("acme", GH)
    assert j.apply_url == "https://job-boards.greenhouse.io/acme/jobs/42"
    assert j.description == "SQL & Python"


def test_lever_parse():
    [j] = lever.parse("acme", LV)
    assert "SQL" in j.description and j.extra["workplaceType"] == "remote"
    assert j.posted_at.startswith("2025-12-01")


def test_ashby_parse_skips_unlisted():
    jobs = ashby.parse("acme", AS)
    assert len(jobs) == 1 and jobs[0].location == "Canada (Remote)"


def test_tracker_dedupes_and_tracks(tmp_path):
    db = Tracker(str(tmp_path / "t.db"))
    [j] = greenhouse.parse("acme", GH)
    assert db.upsert_job(j) is True
    assert db.upsert_job(j) is False
    db.set_score(j.key, 85, {}, "shortlisted")
    assert db.by_status("shortlisted")[0]["score"] == 85
    db.set_status(j.key, "applied")
    assert db.applied_today() == 1
    db.set_score(j.key, 10, {}, "rejected")  # must not overwrite an applied job
    assert db.get(j.key)["status"] == "applied"


def test_cover_letter_number_check():
    cv = "Built a dashboard used by 40 staff; cut report time 30%."
    assert cover_letter.unsupported_numbers("I cut report time 30% for 40 staff.", cv) == []
    assert cover_letter.unsupported_numbers("I grew revenue 250%.", cv) == ["250%"]
