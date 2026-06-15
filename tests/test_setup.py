"""
בדיקות ל-setup (bootstrap) — בחירת הצעדים לפי קבצים קיימים, offline.
מאמת שפרויקט מלא (motsf) מריץ את כל הצעדים ושפרויקט מינימלי (demo)
מדלג ברוך על קבצים חסרים, בלי org.
"""

from pathlib import Path

import sf

ROOT = Path(__file__).resolve().parent.parent


def _labels(project_name):
    project = sf.load_project(ROOT / "projects" / project_name)
    return [label for label, _func in sf.setup_steps(project)]


def test_setup_steps_motsf_full():
    """motsf כולל את כל קבצי הקלט — כל ששת הצעדים רצים, בסדר הנכון."""
    labels = _labels("motsf")
    assert labels == [label for label, _f, _fn in sf.SETUP_SEQUENCE]
    assert len(labels) == 6


def test_setup_steps_demo_skips_missing():
    """demo בלי quick_actions/dashboard — הצעדים האלה מדולגים."""
    labels = _labels("demo")
    joined = " ".join(labels)
    assert "Quick Actions" not in joined
    assert "dashboard" not in joined
    # אבל שדות/זרימות/עמוד בית/דמו כן קיימים ב-demo
    assert any("fields" in label for label in labels)
    assert any("home" in label for label in labels)


def test_setup_steps_preserve_sequence_order():
    """הצעדים שנבחרים שומרים על סדר ה-SETUP_SEQUENCE (לא מתערבבים)."""
    full_order = [label for label, _f, _fn in sf.SETUP_SEQUENCE]
    labels = _labels("demo")
    assert labels == [label for label in full_order if label in labels]
