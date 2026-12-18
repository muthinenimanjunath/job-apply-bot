# jobbot: a job application pipeline

![tests](../../actions/workflows/tests.yml/badge.svg)

A Python tool that watches company job boards, scores each new posting against my CV, and fills in the application form for me. By default I review the filled form and click Submit myself. Optionally, it submits strong matches on its own.

```
fetch postings ──► filter & score ──► (cover letter) ──► fill form ──► review / submit ──► track
 Greenhouse API      title, skills,      Claude API,       Playwright     human or auto      SQLite
 Lever API           location, level     fact-checked                                        + CSV
 Ashby API
```

## Why I built it this way

- **Uses official public APIs, not scraping.** Greenhouse, Lever and Ashby all publish job-board APIs, so collecting postings is reliable and within their rules.
- **Scoring you can explain.** Every score breaks down into title, skills, location and seniority points, and `show` tells you exactly why a job ranked where it did. No black box.
- **Never guesses.** The bot fills a screening question only when a rule in the config answers it. If a required question has no rule, the job is handed back to me.
- **Respects bot checks.** If a form has a CAPTCHA, the bot stops and leaves it for me. It never tries to solve or get around one. It also doesn't touch LinkedIn or Indeed, whose terms ban automated applications.
- **Caps applications.** There's a daily limit, and it only applies to jobs above a minimum score. Ten well-matched applications beat a hundred generic ones.
- **Turns the search into data.** `stats` shows the application funnel and which skills employers ask for that aren't on my CV yet.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium         # or set browser_channel: chrome in config

cp config.example.yaml config.yaml  # then edit it
mkdir resume                        # put resume.pdf in here
```

`config.yaml`, `resume/`, `data/` and `output/` are git-ignored, so personal details never get committed.

### Finding company boards

Open a company's careers page and click into any job. The URL shows which system it uses and its slug:

| URL looks like | Add under | Slug |
|---|---|---|
| `job-boards.greenhouse.io/shopify/jobs/123` | `greenhouse` | `shopify` |
| `jobs.lever.co/acme/abc-123` | `lever` | `acme` |
| `jobs.ashbyhq.com/cohere/...` | `ashby` | `cohere` |

Run `python -m jobbot fetch -v` to confirm each slug works.

## Usage

```bash
python -m jobbot fetch              # pull new postings, score them, shortlist the good ones
python -m jobbot list               # shortlisted jobs, best first
python -m jobbot show 12            # score breakdown and skill gaps for one job
python -m jobbot apply              # fill the top 5 shortlisted forms (review mode: you click Submit)
python -m jobbot apply 12 15        # specific jobs
python -m jobbot mark 12 interview --note "phone screen Jan 5"
python -m jobbot stats              # funnel and most-requested missing skills
python -m jobbot export             # output/applications.csv for Power BI / Excel
python -m jobbot run                # fetch + apply in one go
python -m jobbot rescore            # after changing skills or search settings
```

### Modes

| | `review` (default) | `auto` |
|---|---|---|
| Fills the form | ✓ | ✓ |
| Who clicks Submit | you | the bot, only if every required question is answered, there's no CAPTCHA, and score ≥ `auto_submit_min_score` |
| Otherwise | | the job is marked `needs_manual` for you |

Start in review mode for a week or two. Every time the bot flags an unanswered question, add a rule to `answers`. Turn on auto mode once the forms come back complete.

### Cover letters (optional)

Set `cover_letter.enabled: true`, run `pip install anthropic`, and set `ANTHROPIC_API_KEY`. Claude writes each letter using only facts from your CV. A check then flags any number in the letter that doesn't appear in the CV. Read every letter before it goes out.

### Which forms get filled

| Platform | Fetch & score | Auto-fill |
|---|---|---|
| Greenhouse | ✓ | ✓ |
| Lever | ✓ | ✓ |
| Ashby | ✓ | ✓ |

Workday and other systems aren't supported. Each company sets up its forms differently, and they need an account per employer.

## Tests

```bash
pip install pytest
pytest -q
```

The form tests run the real filler against local copies of Greenhouse-, Lever- and Ashby-style forms. They cover automatic submission, handing over unanswered required questions, stopping at a CAPTCHA, and the score threshold.

## Project layout

```
jobbot/
  sources/       greenhouse.py, lever.py, ashby.py: API clients
  scoring.py     filters and 0-100 score
  db.py          SQLite tracker
  apply/         Playwright form fillers (greenhouse, lever, ashby) and review/auto logic
  cover_letter.py
  cli.py
tests/
config.example.yaml
```
