"""Parsing and fetching for Workable, SmartRecruiters and Workday, with the network mocked."""
import pytest

from jobbot.scoring import title_prefilter
from jobbot.sources import fetch_all, smartrecruiters, workable, workday

WK = {"name": "Acme", "jobs": [
    {"title": "Data Analyst", "shortcode": "ABC123", "url": "https://apply.workable.com/j/ABC123",
     "application_url": "https://apply.workable.com/j/ABC123/apply", "city": "Toronto",
     "state": "Ontario", "country": "Canada", "telecommuting": False,
     "description": "<p>SQL and <b>Power BI</b></p>", "requirements": "<li>2 years</li>",
     "published_on": "2026-12-10"},
    {"title": "BI Analyst", "shortcode": "XYZ9", "telecommuting": True,
     "location": {"location_str": "Canada", "country": "Canada"}, "description": "Tableau"},
]}


def test_workable_parse():
    a, b = workable.parse("acme", WK)
    assert a.job_id == "ABC123" and a.location == "Toronto, Ontario, Canada"
    assert a.apply_url.endswith("/ABC123/apply") and "Power BI" in a.description
    assert b.location == "Canada (Remote)"
    assert b.apply_url == "https://apply.workable.com/acme/j/XYZ9/apply/"


SR_LIST = {"totalFound": 2, "offset": 0, "limit": 100, "content": [
    {"id": "744000001", "name": "Junior Data Analyst", "releasedDate": "2026-12-01T10:00:00Z",
     "location": {"city": "Toronto", "region": "ON", "country": "ca", "remote": False}},
    {"id": "744000002", "name": "Senior Software Engineer",
     "location": {"city": "Austin", "country": "us", "remote": True}},
]}
SR_DETAIL = {"postingUrl": "https://jobs.smartrecruiters.com/Acme/744000001-junior-data-analyst",
             "applyUrl": "https://jobs.smartrecruiters.com/oneclick-ui/company/Acme/publication/u1",
             "jobAd": {"sections": {"jobDescription": {"title": "About", "text": "<p>Excel, SQL</p>"},
                                    "qualifications": {"title": "You", "text": "<ul><li>Python</li></ul>"}}}}


def test_smartrecruiters_fetch_only_details_kept_titles(monkeypatch):
    calls = []

    def fake_get(url, params=None, **_):
        calls.append(url)
        return SR_DETAIL if url.endswith("/744000001") else SR_LIST
    monkeypatch.setattr(smartrecruiters, "get_json", fake_get)
    jobs = smartrecruiters.fetch("Acme", keep=lambda t: "senior" not in t.lower())
    assert len(jobs) == 1 and len(calls) == 2  # one list call, one detail call
    [j] = jobs
    assert j.location == "Toronto, ON, CA"
    assert "Python" in j.description and j.apply_url.endswith("/publication/u1")


def test_workday_site_url_parsing():
    assert workday.parse_site("https://rbc.wd3.myworkdayjobs.com/en-US/RBCGLOBAL1/job/x") == \
        ("rbc.wd3.myworkdayjobs.com", "rbc", "RBCGLOBAL1")
    assert workday.parse_site("acme.wd5.myworkdayjobs.com/Careers")[1:] == ("acme", "Careers")
    with pytest.raises(ValueError):
        workday.parse_site("https://careers.acme.com/jobs")


def test_workday_fetch_searches_dedupes_and_filters(monkeypatch):
    posts = [{"title": "Data Analyst", "externalPath": "/job/Toronto-ON/Data-Analyst_R-101",
              "locationsText": "Toronto, ON", "postedOn": "Posted Today"},
             {"title": "Senior Manager, Risk", "externalPath": "/job/Toronto-ON/Senior-Manager_R-102",
              "locationsText": "Toronto, ON"}]
    searches, details = [], []

    def fake_post(url, body, **_):
        searches.append(body["searchText"])
        assert url == "https://acme.wd3.myworkdayjobs.com/wday/cxs/acme/Careers/jobs"
        return {"total": 2, "jobPostings": posts}

    def fake_get(url, **_):
        details.append(url)
        return {"jobPostingInfo": {"title": "Data Analyst", "jobDescription": "<p>SQL, Tableau</p>",
                                   "location": "Toronto, ON", "startDate": "2026-12-15",
                                   "externalUrl": "https://acme.wd3.myworkdayjobs.com/Careers/job/Toronto-ON/Data-Analyst_R-101"}}
    monkeypatch.setattr(workday, "post_json", fake_post)
    monkeypatch.setattr(workday, "get_json", fake_get)
    jobs = workday.fetch("https://acme.wd3.myworkdayjobs.com/Careers",
                         keep=lambda t: "senior" not in t.lower(), terms=["data analyst", "bi analyst"])
    assert searches == ["data analyst", "bi analyst"]
    assert len(jobs) == 1 and len(details) == 1  # deduped across searches, senior filtered
    j = jobs[0]
    assert j.job_id == "R-101" and j.company == "acme/Careers" and "Tableau" in j.description
    assert j.apply_url.endswith("Data-Analyst_R-101/apply")


def test_title_prefilter(cfg):
    keep = title_prefilter(cfg)
    assert keep("Data Analyst, Marketing")
    assert keep("Analytics Associate")
    assert not keep("Senior Data Analyst")
    assert not keep("Software Engineer")


def test_fetch_all_passes_filter_only_to_slow_sources(monkeypatch):
    from jobbot import sources
    seen = {}
    monkeypatch.setitem(sources.FETCHERS, "workable", lambda slug: seen.setdefault("wk", slug) and [])
    monkeypatch.setitem(sources.FETCHERS, "workday",
                        lambda slug, keep=None, terms=None: seen.setdefault("wd", (keep, terms)) and [])
    fetch_all({"workable": ["acme"], "workday": ["https://a.wd1.myworkdayjobs.com/X"], "bogus": ["x"]},
              keep=str.isupper, terms=["data analyst"])
    assert seen["wk"] == "acme" and seen["wd"] == (str.isupper, ["data analyst"])
