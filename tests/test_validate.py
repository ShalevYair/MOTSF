"""
בדיקה ש-`sf.py validate` (הריצה offline) ירוק על כל הפרויקטים.
מייבא את sf כמודול — main() לא רץ (אין __main__) — ומשתמש בפונקציות האמיתיות.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sf  # noqa: E402 — אחרי הוספת השורש ל-sys.path


@pytest.mark.parametrize("project", ["motsf", "demo"])
def test_validate_green(project):
    cfg = sf.load_project(str(ROOT / "projects" / project))
    assert sf.cmd_validate(cfg) is True
