"""Filter and score postings against your profile.

Score is 0-100 and fully explainable (no AI needed), so you can show *why* a job ranked high.
  - Title match       up to 35
  - Skill coverage    up to 45  (share of the posting's recognised skills that you have)
  - Location fit      up to 10
  - Seniority fit     up to 10  (penalises senior/lead roles and high years-of-experience asks)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import Job
from .text import contains_term, normalise

# A broad dictionary of analytics/BI/ML skills that can appear in postings.
# Your own `skills` list from config is added to this automatically.
SKILL_VOCAB = [
    "sql", "python", "r", "excel", "power bi", "tableau", "looker", "dax", "power query",
    "pandas", "numpy", "scikit-learn", "machine learning", "statistics", "a/b testing",
    "etl", "data modeling", "data warehouse", "snowflake", "bigquery", "redshift", "dbt",
    "airflow", "spark", "databricks", "aws", "azure", "gcp", "git", "jupyter",
    "data visualization", "dashboards", "google analytics", "vba", "sas", "spss",
    "postgresql", "mysql", "sql server", "ssis", "ssrs", "alteryx", "kpi", "forecasting",
    "regression", "deep learning", "tensorflow", "pytorch", "nlp", "looker studio",
]

SENIOR_WORDS = ["senior", "sr", "lead", "principal", "staff", "manager", "director", "head of", "vp", "ii", "iii"]
JUNIOR_WORDS = ["junior", "jr", "entry", "entry level", "associate", "graduate", "new grad", "intern", "co-op"]
_LEVEL_ONE = re.compile(r"(?<![a-z0-9])(i|1)\s*$|(?<![a-z0-9])(i|1)\s*[,(\-–]")
_YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|to)?\s*\d{0,2}\s*\+?\s*years?", re.I)


@dataclass
class ScoreResult:
    score: int
    title: int
    skills: int
    location: int
    seniority: int
    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    rejected: str = ""   # non-empty = filtered out, with the reason


def score_job(job: Job, cfg: dict) -> ScoreResult:
    search = cfg.get("search", {})
    title = normalise(job.title)
    desc = job.description or ""

    # ---- hard filters ----
    for word in search.get("exclude_title_words", []):
        if contains_term(title, word):
            return ScoreResult(0, 0, 0, 0, 0, rejected=f"title contains '{word}'")
    loc_score, loc_reason = _location(job, search)
    if loc_score < 0:
        return ScoreResult(0, 0, 0, 0, 0, rejected=loc_reason)

    # ---- title ----
    t_score = 0
    for kw in search.get("titles", []):
        if contains_term(title, kw):
            t_score = 35
            break
    if not t_score:
        hits = sum(contains_term(title, w) for w in search.get("title_words", []))
        t_score = min(25, hits * 12)

    # ---- skills ----
    mine = [s.lower() for s in cfg.get("skills", [])]
    vocab = sorted(set(SKILL_VOCAB) | set(mine))
    wanted = [s for s in vocab if contains_term(desc, s) or contains_term(job.title, s)]
    matched = [s for s in wanted if s in mine]
    missing = [s for s in wanted if s not in mine]
    if wanted:
        s_score = round(45 * len(matched) / len(wanted))
    else:
        s_score = 15  # posting names no recognisable skills; neutral-ish

    # ---- seniority ----
    sen_score, sen_reason = _seniority(title, desc, cfg)

    total = max(0, min(100, t_score + s_score + loc_score + sen_score))
    reasons = [
        f"title {t_score}/35",
        f"skills {s_score}/45 ({len(matched)}/{len(wanted)} matched)",
        f"location {loc_score}/10 ({loc_reason})",
        f"seniority {sen_score}/10 ({sen_reason})",
    ]
    return ScoreResult(total, t_score, s_score, loc_score, sen_score, matched, missing, reasons)


def _location(job: Job, search: dict) -> tuple[int, str]:
    loc = (job.location + " " + job.extra.get("workplaceType", "")).lower()
    wanted = [w.lower() for w in search.get("locations", [])]
    allow_remote = search.get("allow_remote", True)
    if not wanted:
        return 10, "no location filter"
    if any(w in loc for w in wanted):
        return 10, "preferred location"
    if allow_remote and "remote" in loc:
        # "Remote - US" style restrictions
        blocked = [b.lower() for b in search.get("remote_excluded_regions", [])]
        if any(b in loc for b in blocked):
            return -1, f"remote but restricted ({job.location})"
        return 7, "remote"
    return -1, f"location '{job.location}' not in your list"


def _seniority(title: str, desc: str, cfg: dict) -> tuple[int, str]:
    max_years = cfg.get("search", {}).get("max_years_experience", 3)
    if any(contains_term(title, w) for w in SENIOR_WORDS):
        return -20, "senior title"
    years = [int(m.group(1)) for m in _YEARS.finditer(desc) if 0 < int(m.group(1)) < 20]
    asked = min(years) if years else None
    if asked is not None and asked > max_years:
        return -10, f"asks {asked}+ years"
    if any(contains_term(title, w) for w in JUNIOR_WORDS) or _LEVEL_ONE.search(title):
        return 10, "junior/entry title"
    if asked is not None:
        return 8, f"asks {asked} years"
    return 6, "level not stated"


def title_prefilter(cfg: dict):
    """Cheap title-only check used before fetching full postings from slow sources.
    Lenient on purpose: anything that could earn title points passes."""
    search = cfg.get("search", {})
    excluded = search.get("exclude_title_words", [])
    wanted = list(search.get("titles", [])) + list(search.get("title_words", []))

    def keep(title: str) -> bool:
        t = normalise(title)
        if any(contains_term(t, w) for w in excluded):
            return False
        return not wanted or any(contains_term(t, w) for w in wanted)
    return keep
