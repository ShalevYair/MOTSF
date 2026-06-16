"""
בדיקה ש-`validate` (הריצה offline) ירוק על כל הפרויקטים.
מייבא את ה-CLI מהחבילה (sftools.cli) ומשתמש בפונקציות האמיתיות.
"""

from pathlib import Path

import pytest

from sftools import cli

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("project", ["motsf", "demo"])
def test_validate_green(project):
    cfg = cli.load_project(str(ROOT / "projects" / project))
    assert cli.cmd_validate(cfg) is True
