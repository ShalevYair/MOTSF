"""
בדיקות יחידה לגנרטורים של sftools — פונקציות טהורות שמחזירות XML, נבדקות
בלי org ובלי jwt. כל קובץ שנוצר חייב להיות well-formed XML, ובנוסף כמה
תכונות ספציפיות שנלמדו ב-LESSONS.md (סדר אלמנטים אלפביתי, גזירת קשרים וכו').
"""

import json
from pathlib import Path
from xml.dom.minidom import parseString

import pytest

from sftools.generators.fields import build_fields_package, field_xml
from sftools.generators.flows import (
    build_flows_package, validation_flow_xml, action_flow_xml)
from sftools.generators.app import build_home_packages_split
from sftools.generators.reports import (
    build_reports_dashboard_package, report_type_name)
from sftools.generators.quickactions import build_actions_package
from sftools.generators.layouts import layout_xml

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ["motsf", "demo"]


# ---------------------------------------------------------------------------
# עזרי טעינה
# ---------------------------------------------------------------------------

def _load(project, filename):
    path = ROOT / "projects" / project / filename
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _prepare_flow_specs(project):
    """כמו sf.load_flow_specs: ממיר רשימות JSON ל-tuples שהמחולל מצפה להם."""
    specs = _load(project, "flows_validations.json") or []
    actions = _load(project, "flows_actions.json")
    if actions:
        specs += actions
    for f in specs:
        f["conditions"] = [(c[0], c[1], (c[2][0], c[2][1])) for c in f["conditions"]]
        for create in f.get("creates", []):
            create["fields"] = {k: (v[0], v[1]) for k, v in create["fields"].items()}
        if f.get("updates"):
            f["updates"] = {k: (v[0], v[1]) for k, v in f["updates"].items()}
    return specs


def _assert_well_formed(files):
    """כל ערך שנראה כמו XML חייב להתפענח בלי שגיאה."""
    for path, content in files.items():
        if str(content).lstrip().startswith("<"):
            parseString(content)  # זורק על XML פגום


# ---------------------------------------------------------------------------
# well-formed לכל הגנרטורים, על שני הפרויקטים
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("project", PROJECTS)
def test_fields_well_formed(project):
    specs = _load(project, "fields.json")
    _assert_well_formed(build_fields_package(specs))


@pytest.mark.parametrize("project", PROJECTS)
def test_flows_well_formed(project):
    specs = _prepare_flow_specs(project)
    _assert_well_formed(build_flows_package(specs))


@pytest.mark.parametrize("project", PROJECTS)
def test_home_well_formed(project):
    cfg = _load(project, "app_home.json")
    infra, app = build_home_packages_split(cfg)
    _assert_well_formed(infra)
    _assert_well_formed(app)


def test_dashboard_well_formed():
    d = _load("motsf", "dashboard.json")
    files = build_reports_dashboard_package(
        d["reports"], d["dashboard"], "u@example.com",
        d["report_folder"], d["dashboard_folder"])
    _assert_well_formed(files)


def test_actions_well_formed():
    _assert_well_formed(build_actions_package(_load("motsf", "quick_actions.json")))


def test_layouts_well_formed():
    for spec in _load("motsf", "layouts.json"):
        parseString(layout_xml(spec))


# ---------------------------------------------------------------------------
# רגרסיה — שני הבאגים ממבחן העשן (IMPROVEMENT_PLAN שלב 0.2)
# ---------------------------------------------------------------------------

def test_picklist_accepts_both_keys():
    """באג #1: Picklist צריך לתמוך גם ב-picklist_values וגם ב-values."""
    a = field_xml({"name": "A__c", "label": "A", "type": "Picklist",
                   "picklist_values": ["x", "y"]})
    b = field_xml({"name": "A__c", "label": "A", "type": "Picklist",
                   "values": ["x", "y"]})
    for xml in (a, b):
        assert "<fullName>x</fullName>" in xml
        assert "<fullName>y</fullName>" in xml


def test_lookup_relationship_name_optional():
    """באג #2: Lookup ללא relationship_name — נגזר אוטומטית, לא קורס."""
    xml = field_xml({"name": "LicenseId__c", "label": "רישיון", "type": "Lookup",
                     "reference_to": "License__c"})
    parseString("<r>" + xml + "</r>")  # well-formed
    assert "<relationshipName>" in xml
    # שם הקשר לא מסתיים ב-'_' (rstrip בקוד) ולא ארוך מ-40
    rn = xml.split("<relationshipName>")[1].split("</relationshipName>")[0]
    assert 0 < len(rn) <= 40 and not rn.endswith("_")


# ---------------------------------------------------------------------------
# תכונות ספציפיות מ-LESSONS.md
# ---------------------------------------------------------------------------

def test_action_flow_requires_creates_or_updates():
    """זרימת פעולה ריקה (בלי creates/updates) חייבת להיכשל בבירור."""
    spec = {"kind": "action", "name": "Empty", "label": "ריק",
            "object": "Request__c", "logic": "and",
            "conditions": [("$Record.X__c", "EqualTo", ("boolean", True))]}
    with pytest.raises(ValueError):
        action_flow_xml(spec)


def test_validation_flow_has_error_and_start():
    spec = {"kind": "validation", "name": "V", "label": "ולידציה",
            "object": "Request__c", "logic": "and",
            "conditions": [("$Record.StatusCd__c", "EqualTo", ("number", 2))],
            "error": "שגיאה"}
    xml = validation_flow_xml(spec)
    parseString(xml)
    assert "<customErrors>" in xml
    assert "RecordBeforeSave" in xml


def test_report_type_name_custom_entity_prefix():
    """report type של custom object: CustomEntity$Obj__c (לקח מ-LESSONS)."""
    assert report_type_name("Request__c") == "CustomEntity$Request__c"


def test_picklist_number_value_not_used_for_picklist():
    """Picklist תמיד stringValue, לא numberValue (לקח מ-LESSONS)."""
    xml = field_xml({"name": "S__c", "label": "S", "type": "Picklist",
                     "values": ["נקלטה"]})
    assert "<numberValue>" not in xml


# ---------------------------------------------------------------------------
# api_version פרמטרי — לא קשיח 60.0
# ---------------------------------------------------------------------------

def test_api_version_threads_into_package():
    """גרסת API מותאמת מגיעה ל-package.xml של כל גנרטור."""
    specs = _load("motsf", "fields.json")
    files = build_fields_package(specs, "61.0")
    assert "<version>61.0</version>" in files["package.xml"]

    flow_files = build_flows_package(_prepare_flow_specs("motsf"), "59.0")
    assert "<version>59.0</version>" in flow_files["package.xml"]
    # apiVersion גם בתוך קובץ ה-Flow עצמו
    any_flow = next(c for p, c in flow_files.items() if p.endswith(".flow"))
    assert "<apiVersion>59.0</apiVersion>" in any_flow
