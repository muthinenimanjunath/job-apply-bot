# Changelog

## v1.1.0 (2026-12-19)

More job sites.

- Fetches postings from Workable, SmartRecruiters and Workday career sites
- Auto-fills Workable application forms
- Fills the first step of SmartRecruiters applications and always hands them to you (never auto-submits)
- Workday jobs are scored like any other and open in your browser to finish, since Workday needs an account per employer
- SmartRecruiters and Workday only download full postings for titles that pass your search filter; Workday is searched by your `search.titles`
- Config check now rejects unknown platform names and lists the supported ones

## v1.0.0 (2026-12-18)

First release.

- Fetches postings from Greenhouse, Lever and Ashby public job-board APIs
- Explainable 0-100 match score (title, skills, location, seniority) with skill-gap report
- Auto-fills application forms on Greenhouse, Lever and Ashby with Playwright
- Review mode (you click Submit) and auto mode (submits only complete, high-scoring, CAPTCHA-free forms)
- Rule-based screening answers; unanswered required questions are handed back, never guessed
- Daily application cap
- SQLite tracker, funnel stats, CSV export for Power BI / Excel
- Optional AI-written cover letters with a fact check against the CV
- Test suite and GitHub Actions CI
