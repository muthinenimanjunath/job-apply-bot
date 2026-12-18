import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def cfg(tmp_path):
    resume = tmp_path / "resume.pdf"
    resume.write_bytes(b"%PDF-1.4 fake")
    return {
        "mode": "review", "auto_submit_min_score": 80, "max_applications_per_day": 15,
        "min_score": 60, "db_path": str(tmp_path / "jobs.db"), "output_dir": str(tmp_path / "out"),
        "headless": True, "browser_channel": os.environ.get("JOBBOT_BROWSER_CHANNEL"),
        "cover_letter": {"enabled": False, "model": "x"},
        "profile": {"first_name": "Alex", "last_name": "Test", "email": "m@example.com",
                    "phone": "+1 555 555 5555", "location": "Toronto, Ontario",
                    "linkedin": "https://linkedin.com/in/test", "github": "https://github.com/test",
                    "resume_pdf": str(resume)},
        "skills": ["sql", "python", "excel", "power bi", "tableau", "statistics"],
        "search": {
            "titles": ["data analyst", "bi analyst"],
            "title_words": ["data", "analyst", "analytics"],
            "exclude_title_words": ["senior", "director"],
            "max_years_experience": 3,
            "locations": ["toronto", "ontario", "canada"],
            "allow_remote": True,
            "remote_excluded_regions": ["us only", "united states"],
        },
        "companies": {"greenhouse": ["acme"]},
        "answers": [
            {"match": "authori[sz]ed to work", "answer": "Yes"},
            {"match": "spons?or", "answer": "No"},
            {"match": "how did you hear", "answer": "Company website"},
            {"match": "gender", "answer": "Prefer not to say"},
        ],
    }
