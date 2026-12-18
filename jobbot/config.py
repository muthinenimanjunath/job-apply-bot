"""Load and validate config.yaml."""
from __future__ import annotations

from pathlib import Path

import yaml

DEFAULTS = {
    "mode": "review",              # review = fill the form, you click Submit. auto = bot submits.
    "auto_submit_min_score": 80,   # only used in auto mode
    "max_applications_per_day": 15,
    "min_score": 60,
    "db_path": "data/jobs.db",
    "output_dir": "output",
    "headless": False,
    "cover_letter": {"enabled": False, "model": "claude-sonnet-5-5"},
    "answers": [],
}


class ConfigError(ValueError):
    pass


def load(path: str | Path = "config.yaml") -> dict:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"{p} not found. Copy config.example.yaml to config.yaml and fill it in.")
    cfg = {**DEFAULTS, **(yaml.safe_load(p.read_text(encoding="utf-8")) or {})}
    cfg["cover_letter"] = {**DEFAULTS["cover_letter"], **(cfg.get("cover_letter") or {})}
    _validate(cfg, base=p.parent)
    return cfg


def _validate(cfg: dict, base: Path) -> None:
    if cfg["mode"] not in ("review", "auto"):
        raise ConfigError("mode must be 'review' or 'auto'")
    prof = cfg.get("profile") or {}
    for key in ("first_name", "last_name", "email", "resume_pdf"):
        if not prof.get(key):
            raise ConfigError(f"profile.{key} is required")
    placeholders = [k for k, v in prof.items()
                    if isinstance(v, str) and ("YOUR_" in v or "example.com" in v or "your-" in v)]
    if placeholders and cfg.get("allow_placeholders") is not True:
        raise ConfigError(f"replace the placeholder values in profile: {', '.join(placeholders)}")
    resume = (base / prof["resume_pdf"]).resolve()
    if not resume.exists():
        raise ConfigError(f"resume not found at {resume}")
    prof["resume_pdf"] = str(resume)
    if cfg.get("resume_text"):
        cfg["resume_text"] = str((base / cfg["resume_text"]).resolve())
    if not cfg.get("skills"):
        raise ConfigError("skills: list at least a few skills from your CV (used for scoring)")
    if not cfg.get("companies"):
        raise ConfigError("companies: add at least one job board (see config.example.yaml)")
    from .sources import FETCHERS
    unknown = [k for k in cfg["companies"] if k not in FETCHERS]
    if unknown:
        raise ConfigError(f"companies: unknown platform(s) {', '.join(unknown)}. "
                          f"Supported: {', '.join(FETCHERS)}")
