"""
בדיקות לוולידציית הסכמה (sftools.config) — הפרויקטים האמיתיים תקינים,
וקונפיג שבור מקבל שגיאות ממוקדות וברורות.
"""

import json
from pathlib import Path

import pytest

from sftools.config import validate_project_config

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("project", ["motsf", "demo"])
def test_real_projects_have_no_config_errors(project):
    assert validate_project_config(ROOT / "projects" / project) == []


def test_missing_project_json(tmp_path):
    errors = validate_project_config(tmp_path)
    assert errors and "project.json" in errors[0]


def _write(tmp_path, name, data):
    (tmp_path / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_broken_fields_reported(tmp_path):
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "X__c", "name": "A__c", "label": "A"},          # חסר type
        {"object": "X__c", "name": "B__c", "label": "B", "type": "Frobnicate"},  # type לא חוקי
        {"object": "X__c", "name": "C__c", "label": "C", "type": "Lookup"},      # אין reference_to
        {"object": "X__c", "name": "D__c", "label": "D", "type": "Picklist"},    # אין values
    ])
    errors = validate_project_config(tmp_path)
    joined = "\n".join(errors)
    assert "fields.json[0]" in joined and "type" in joined
    assert "לא נתמך" in joined
    assert "reference_to" in joined
    assert "Picklist" in joined


def test_action_flow_without_creates_or_updates(tmp_path):
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "X__c", "name": "A__c", "label": "A", "type": "Checkbox"}])
    _write(tmp_path, "flows_actions.json", [
        {"kind": "action", "name": "F", "label": "F", "object": "X__c",
         "logic": "and",
         "conditions": [["$Record.A__c", "EqualTo", ["boolean", True]]]}])
    errors = validate_project_config(tmp_path)
    assert any("creates" in e and "updates" in e for e in errors)


def test_empty_objects_list_reported(tmp_path):
    _write(tmp_path, "project.json", {"name": "T", "objects": []})
    _write(tmp_path, "fields.json", [])
    errors = validate_project_config(tmp_path)
    assert any("objects" in e for e in errors)
