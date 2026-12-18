"""Command line interface:  python -m jobbot <command>"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from collections import Counter
from pathlib import Path

from . import config as config_mod
from .db import STATUSES, Tracker
from .models import Job
from .scoring import score_job


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jobbot", description="Find, score and apply to jobs.")
    ap.add_argument("-c", "--config", default="config.yaml")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("fetch", help="pull new postings from your boards and score them")
    sub.add_parser("rescore", help="re-score unapplied jobs (after editing config)")
    p = sub.add_parser("list", help="show jobs")
    p.add_argument("--status", default="shortlisted", help=f"one of {STATUSES} or 'all'")
    p.add_argument("--limit", type=int, default=30)
    p = sub.add_parser("show", help="details and score breakdown for one job")
    p.add_argument("id")
    p = sub.add_parser("apply", help="fill (and in auto mode, submit) applications")
    p.add_argument("ids", nargs="*", help="job ids from `list`; default = best shortlisted")
    p.add_argument("--limit", type=int, default=5)
    p = sub.add_parser("mark", help="record an outcome, e.g. interview or offer")
    p.add_argument("id")
    p.add_argument("status", choices=STATUSES)
    p.add_argument("--note", default="")
    sub.add_parser("stats", help="your job search funnel and skill gaps")
    p = sub.add_parser("export", help="export the tracker to CSV (e.g. for Power BI)")
    p.add_argument("path", nargs="?", default="output/applications.csv")
    p = sub.add_parser("run", help="fetch, then apply to the best new matches")
    p.add_argument("--limit", type=int, default=5)

    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(message)s")
    try:
        cfg = config_mod.load(args.config)
    except config_mod.ConfigError as exc:
        print(f"Config problem: {exc}", file=sys.stderr)
        return 2
    db = Tracker(cfg["db_path"])
    return COMMANDS[args.cmd](db, cfg, args) or 0


# ---------------- commands ----------------

def cmd_fetch(db, cfg, args):
    from .scoring import title_prefilter
    from .sources import fetch_all
    jobs = fetch_all(cfg["companies"], keep=title_prefilter(cfg),
                     terms=cfg.get("search", {}).get("titles") or None)
    new = [j for j in jobs if db.upsert_job(j)]
    shortlisted = _score_rows(db, cfg, [db.get(j.key) for j in new])
    print(f"Fetched {len(jobs)} postings, {len(new)} new, {shortlisted} shortlisted "
          f"(score >= {cfg['min_score']}).")
    if shortlisted:
        print("Run `python -m jobbot list` to see them.")


def cmd_rescore(db, cfg, args):
    rows = db.by_status("new", "rejected", "shortlisted", limit=100000)
    n = _score_rows(db, cfg, rows)
    print(f"Re-scored {len(rows)} jobs; {n} shortlisted.")


def _score_rows(db, cfg, rows) -> int:
    count = 0
    for row in rows:
        job = _row_to_job(row)
        res = score_job(job, cfg)
        ok = not res.rejected and res.score >= cfg["min_score"]
        detail = {"reasons": res.reasons, "matched": res.matched_skills,
                  "missing": res.missing_skills, "rejected": res.rejected}
        db.set_score(job.key, res.score, detail, "shortlisted" if ok else "rejected")
        count += ok
    return count


def cmd_list(db, cfg, args):
    rows = db.all_rows() if args.status == "all" else db.by_status(args.status, limit=args.limit)
    if not rows:
        print(f"No jobs with status '{args.status}'.")
        return
    print(f"{'id':>4}  {'score':>5}  {'status':<12} {'company':<16} title / location")
    for r in rows[: args.limit]:
        print(f"{r['rowid']:>4}  {r['score'] if r['score'] is not None else '-':>5}  "
              f"{r['status']:<12} {r['company'][:16]:<16} {r['title'][:55]}  [{r['location'][:30]}]")


def cmd_show(db, cfg, args):
    r = db.get(args.id)
    if not r:
        print("No such job.")
        return 1
    d = json.loads(r["score_detail"] or "{}")
    print(f"{r['title']} @ {r['company']} ({r['source']})\n{r['location']}\n{r['url']}")
    print(f"Status: {r['status']}   Score: {r['score']}")
    if d.get("rejected"):
        print(f"Filtered out: {d['rejected']}")
    for line in d.get("reasons", []):
        print(f"  - {line}")
    if d.get("matched"):
        print(f"You have: {', '.join(d['matched'])}")
    if d.get("missing"):
        print(f"They want, not on your list: {', '.join(d['missing'])}")
    if r["note"]:
        print(f"Note: {r['note']}")


def cmd_apply(db, cfg, args):
    from .apply import apply_to

    rows = [db.get(i) for i in args.ids] if args.ids else db.by_status("shortlisted", limit=args.limit)
    rows = [r for r in rows if r]
    if not rows:
        print("Nothing to apply to. Run `fetch` first, or lower min_score in config.")
        return
    cv_text = None
    for row in rows[: args.limit]:
        if db.applied_today() >= cfg["max_applications_per_day"]:
            print(f"Daily cap of {cfg['max_applications_per_day']} reached. Stopping.")
            break
        if row["status"] in ("applied", "filled"):
            print(f"Already {row['status']}: {row['title']} @ {row['company']}. Skipping.")
            continue
        letter_path = None
        if cfg["cover_letter"]["enabled"]:
            from . import cover_letter
            cv_text = cv_text or cover_letter.load_resume_text(cfg)
            try:
                letter, warnings = cover_letter.generate(dict(row), cv_text, cfg)
                letter_path = str(cover_letter.save(letter, dict(row), cfg["output_dir"]))
                print(f"Cover letter: {letter_path}")
                for w in warnings:
                    print(f"  WARNING: {w}")
            except Exception as exc:
                print(f"  Cover letter skipped: {exc}")
        outcome = apply_to(row, cfg, letter_path)
        db.set_status(row["key"], outcome.status, outcome.note)
        print(f"-> {outcome.status}: {outcome.note}")


def cmd_mark(db, cfg, args):
    r = db.get(args.id)
    if not r:
        print("No such job.")
        return 1
    db.set_status(r["key"], args.status, args.note)
    print(f"{r['title']} @ {r['company']} -> {args.status}")


def cmd_stats(db, cfg, args):
    rows = db.all_rows()
    if not rows:
        print("No data yet. Run `fetch`.")
        return
    by_status = Counter(r["status"] for r in rows)
    applied = sum(by_status[s] for s in ("applied", "interview", "offer", "declined"))
    print(f"Postings seen: {len(rows)}")
    for s in STATUSES:
        if by_status[s]:
            print(f"  {s:<13} {by_status[s]}")
    if applied:
        rate = 100 * (by_status["interview"] + by_status["offer"]) / applied
        print(f"Interview rate: {rate:.0f}% of {applied} applications")

    missing, matched = Counter(), Counter()
    for r in rows:
        d = json.loads(r["score_detail"] or "{}")
        if d.get("rejected"):
            continue
        missing.update(d.get("missing", []))
        matched.update(d.get("matched", []))
    if missing:
        print("\nSkills employers asked for that aren't on your list (worth learning or adding):")
        for skill, n in missing.most_common(10):
            print(f"  {skill:<20} {n} postings")
    if matched:
        print("\nYour most in-demand skills:")
        for skill, n in matched.most_common(8):
            print(f"  {skill:<20} {n} postings")


def cmd_export(db, cfg, args):
    rows = db.all_rows()
    Path(args.path).parent.mkdir(parents=True, exist_ok=True)
    cols = ["rowid", "source", "company", "title", "location", "score", "status",
            "first_seen", "updated_at", "url", "note"]
    with open(args.path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])
    print(f"Wrote {len(rows)} rows to {args.path}")


def cmd_run(db, cfg, args):
    cmd_fetch(db, cfg, args)
    args.ids = []
    cmd_apply(db, cfg, args)


def _row_to_job(row) -> Job:
    return Job(source=row["source"], company=row["company"], job_id=row["job_id"],
               title=row["title"], location=row["location"], url=row["url"],
               apply_url=row["apply_url"], description=row["description"] or "",
               posted_at=row["posted_at"] or "")


COMMANDS = {"fetch": cmd_fetch, "rescore": cmd_rescore, "list": cmd_list, "show": cmd_show,
            "apply": cmd_apply, "mark": cmd_mark, "stats": cmd_stats, "export": cmd_export,
            "run": cmd_run}
