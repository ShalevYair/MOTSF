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


# --- ולידציה חוצת-קבצים: שלמות הפניות ברמת האובייקט ---

def test_field_references_undeclared_object(tmp_path):
    """שדה על אובייקט שלא ברשימת objects — נתפס offline."""
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "Typo__c", "name": "A__c", "label": "A", "type": "Checkbox"}])
    errors = validate_project_config(tmp_path)
    assert any("Typo__c" in e and "objects" in e for e in errors)


def test_lookup_reference_to_undeclared_object(tmp_path):
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "X__c", "name": "L__c", "label": "L", "type": "Lookup",
         "reference_to": "Ghost__c"}])
    errors = validate_project_config(tmp_path)
    assert any("Ghost__c" in e for e in errors)


def test_lookup_to_standard_object_is_ok(tmp_path):
    """Lookup ל-User (אובייקט סטנדרטי, בלי __c) לא מדווח."""
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "X__c", "name": "Owner__c", "label": "O", "type": "Lookup",
         "reference_to": "User"}])
    assert validate_project_config(tmp_path) == []


def test_duplicate_field_definition(tmp_path):
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "X__c", "name": "A__c", "label": "A", "type": "Checkbox"},
        {"object": "X__c", "name": "A__c", "label": "A again", "type": "Checkbox"}])
    errors = validate_project_config(tmp_path)
    assert any("כפול" in e for e in errors)


def test_flow_create_target_undeclared(tmp_path):
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "X__c", "name": "A__c", "label": "A", "type": "Checkbox"}])
    _write(tmp_path, "flows_actions.json", [
        {"kind": "action", "name": "F", "label": "F", "object": "X__c", "logic": "and",
         "conditions": [["$Record.A__c", "EqualTo", ["boolean", True]]],
         "creates": [{"object": "MissingLog__c", "fields": {}}]}])
    errors = validate_project_config(tmp_path)
    assert any("MissingLog__c" in e for e in errors)


def test_app_home_tab_undeclared_object(tmp_path):
    _write(tmp_path, "project.json", {"name": "T", "objects": ["X__c"]})
    _write(tmp_path, "fields.json", [
        {"object": "X__c", "name": "A__c", "label": "A", "type": "Checkbox"}])
    _write(tmp_path, "app_home.json", {
        "flexipage": {"name": "H", "label": "H"},
        "app": {"name": "A", "label": "A", "tabs": ["standard-home", "X__c", "Nope__c"]}})
    errors = validate_project_config(tmp_path)
    # standard-home מדולג; Nope__c מדווח
    assert any("Nope__c" in e for e in errors)
    assert not any("standard-home" in e for e in errors)
