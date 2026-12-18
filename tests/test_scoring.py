from jobbot.models import Job
from jobbot.scoring import score_job
from jobbot.text import contains_term, html_to_text


def job(title, location="Toronto, ON", desc=""):
    return Job("greenhouse", "acme", "1", title, location, "u", "a", desc)


def test_good_junior_match_scores_high(cfg):
    r = score_job(job("Junior Data Analyst", desc="We use SQL, Python and Power BI. 1-2 years experience."), cfg)
    assert not r.rejected
    assert r.score >= 80
    assert set(r.matched_skills) >= {"sql", "python", "power bi"}


def test_excluded_title_is_rejected(cfg):
    assert score_job(job("Senior Data Analyst"), cfg).rejected


def test_wrong_location_rejected(cfg):
    assert score_job(job("Data Analyst", location="Austin, TX"), cfg).rejected


def test_remote_us_only_rejected_but_remote_ok(cfg):
    assert score_job(job("Data Analyst", location="Remote - US only"), cfg).rejected
    r = score_job(job("Data Analyst", location="Remote", desc="SQL"), cfg)
    assert not r.rejected and r.location == 7


def test_years_penalty(cfg):
    low = score_job(job("Data Analyst", desc="SQL. Requires 6+ years of experience."), cfg)
    ok = score_job(job("Data Analyst", desc="SQL. Requires 2 years of experience."), cfg)
    assert low.score < ok.score


def test_missing_skills_reported(cfg):
    r = score_job(job("Data Analyst", desc="SQL, dbt and Snowflake"), cfg)
    assert "dbt" in r.missing_skills and "snowflake" in r.missing_skills


def test_single_letter_skill_edges():
    assert contains_term("experience with R and SQL", "r")
    assert not contains_term("our R&D team", "r")
    assert contains_term("Power BI dashboards", "power bi")
    assert not contains_term("bi-weekly", "bi weekly")


def test_level_i_title_counts_as_junior(cfg):
    r = score_job(job("Data Analyst I", desc="SQL"), cfg)
    assert r.seniority == 10
    r2 = score_job(job("Data Analyst, BI", desc="SQL"), cfg)
    assert r2.seniority != 10  # "BI" must not be read as level I


def test_html_to_text_double_escaped():
    assert html_to_text("&lt;p&gt;Hello &amp;amp; welcome&lt;/p&gt;") == "Hello & welcome"
