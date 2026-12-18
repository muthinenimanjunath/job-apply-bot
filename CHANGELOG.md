# Changelog

## v1.0.0 (2026-12-18)

First release.

- Fetches postings from Greenhouse, Lever and Ashby public job-board APIs
- Explainable 0-100 match score (title, skills, location, seniority) with skill-gap report
- Auto-fills application forms on Greenhouse, Lever and Ashby with Playwright
- Review mode (you click Submit) and auto mode (submits only complete, high-scoring, CAPTCHA-free forms)
- Rule-based screening answers; unanswered required questions are handed back, never guessed
- Daily application cap
- SQLite tracker, funnel stats, CSV export for Power BI / Excel
- Optional Claude-written cover letters with a fact check against the CV
- Test suite and GitHub Actions CI
