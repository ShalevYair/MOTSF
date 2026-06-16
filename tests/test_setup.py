"""
בדיקות ל-setup (bootstrap) — בחירת הצעדים לפי קבצים קיימים, offline.
מאמת שפרויקט מלא (motsf/demo) מריץ את כל הצעדים, ושפרויקט מינימלי
(רק fields.json) מדלג ברוך על הקבצים החסרים, בלי org.
"""

import json
from pathlib import Path

from sftools import cli as sf

ROOT = Path(__file__).resolve().parent.parent


def _labels(project_name):
    project = sf.load_project(ROOT / "projects" / project_name)
    return [label for label, _func in sf.setup_steps(project)]


def test_setup_steps_motsf_full():
    """motsf כולל את כל קבצי הקלט — כל ששת הצעדים רצים, בסדר הנכון."""
    labels = _labels("motsf")
    assert labels == [label for label, _f, _fn in sf.SETUP_SEQUENCE]
    assert len(labels) == 7


def test_setup_steps_demo_full():
    """demo מכסה את כל הגנרטורים (R4) — גם הוא מריץ את ששת הצעדים."""
    labels = _labels("demo")
    assert labels == [label for label, _f, _fn in sf.SETUP_SEQUENCE]
    assert len(labels) == 7


def test_setup_steps_skips_missing(tmp_path):
    """פרויקט מינימלי (רק project.json + fields.json) — שאר הצעדים מדולגים."""
    (tmp_path / "project.json").write_text(
        json.dumps({"name": "Tiny", "objects": ["Widget__c"]}), encoding="utf-8")
    (tmp_path / "fields.json").write_text("[]", encoding="utf-8")
    project = sf.load_project(tmp_path)
    labels = [label for label, _func in sf.setup_steps(project)]
    assert labels == ["אובייקטים (objects)", "שדות (fields)"]


def test_setup_steps_preserve_sequence_order():
    """הצעדים שנבחרים שומרים על סדר ה-SETUP_SEQUENCE (לא מתערבבים)."""
    full_order = [label for label, _f, _fn in sf.SETUP_SEQUENCE]
    labels = _labels("demo")
    assert labels == [label for label in full_order if label in labels]
