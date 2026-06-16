"""
בדיקות offline ל-helpers הטהורים של ה-CLI ולמסלול ה-dispatch.
אינן נוגעות ב-org (אין jwt_login) — מכסות את `sftools.commands` + `sftools.cli`
שעד כה היו כמעט לא-נבדקים.
"""

import json
import sys
from pathlib import Path

import pytest

from sftools import cli, commands

ROOT = Path(__file__).resolve().parent.parent


def test_cli_reexports_match_commands():
    """cli מייצא מחדש את אותם אובייקטים מ-commands (תאימות לאחור)."""
    for name in ("cmd_validate", "load_project", "setup_steps", "SETUP_SEQUENCE",
                 "load_flow_specs", "api_version", "load_json", "header", "COMMANDS"):
        assert getattr(cli, name) is getattr(commands, name)


def test_api_version_default_and_override():
    assert commands.api_version({}) == "60.0"
    assert commands.api_version({"api_version": "61.0"}) == "61.0"


def test_load_project_sets_dir():
    project = commands.load_project(str(ROOT / "projects" / "motsf"))
    assert project["name"]
    assert project["_dir"] == ROOT / "projects" / "motsf"
    assert isinstance(project["objects"], list)


def test_load_json_missing_file_exits(tmp_path):
    project = {"_dir": tmp_path}
    with pytest.raises(SystemExit):
        commands.load_json(project, "nope.json")


def test_load_json_reads_existing(tmp_path):
    (tmp_path / "x.json").write_text('{"a": 1}', encoding="utf-8")
    assert commands.load_json({"_dir": tmp_path}, "x.json") == {"a": 1}


def test_header_prints(capsys):
    commands.header("שלום")
    out = capsys.readouterr().out
    assert "שלום" in out
    assert "=" * 60 in out


def test_load_flow_specs_converts_to_tuples():
    """conditions ב-JSON הן רשימות — load_flow_specs ממיר אותן ל-tuples
    בדיוק כפי שהמחולל מצפה (כולל right צמוד כ-tuple)."""
    project = commands.load_project(str(ROOT / "projects" / "demo"))
    specs = commands.load_flow_specs(project)
    assert specs, "demo חייב לכלול לפחות זרימה אחת"
    for f in specs:
        for cond in f["conditions"]:
            assert isinstance(cond, tuple) and len(cond) == 3
            assert isinstance(cond[2], tuple) and len(cond[2]) == 2


def test_cmd_retrieve_no_items_prints_examples():
    """ללא items — מדפיס דוגמאות ומחזיר False לפני שנוגע ב-client (client=None)."""
    assert commands.cmd_retrieve(None, {}, []) is False


def test_commands_dict_callable():
    assert set(commands.COMMANDS) >= {"fields", "flows", "setup", "test"}
    assert all(callable(fn) for fn in commands.COMMANDS.values())


def test_main_validate_dispatch_exit_zero(monkeypatch):
    """main() עם `validate` רץ offline (בלי jwt_login) ומסיים ב-exit(0)."""
    monkeypatch.setattr(sys, "argv",
                        ["sf", "--project", str(ROOT / "projects" / "demo"), "validate"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 0


def test_main_validate_dispatch_exit_nonzero_on_bad_project(monkeypatch, tmp_path):
    """פרויקט עם JSON שגוי — validate מחזיר exit לא-אפס (רשת ביטחון ל-CI)."""
    (tmp_path / "project.json").write_text(
        json.dumps({"name": "Broken", "objects": ["Widget__c"]}), encoding="utf-8")
    # fields.json לא-תקין מבנית → סכמה נכשלת
    (tmp_path / "fields.json").write_text('{"not": "a list"}', encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["sf", "--project", str(tmp_path), "validate"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
