"""
sftools.config — ולידציית סכמה קלה לקבצי ה-JSON של פרויקט.

מטרה: שגיאת קונפיג מקבלת הודעה ברורה ("fields.json[3]: חסר 'object'")
במקום traceback עמוק מתוך גנרטור ה-XML. בלי תלות חיצונית (jsonschema) —
בדיקות פייתון טהורות, רצות offline.

`validate_project_config(project_dir)` מחזיר רשימת מחרוזות שגיאה (ריקה = תקין).
קבצים אופציונליים שלא קיימים מדולגים. ה-API של הגנרטורים הוא מקור האמת
לדרישות (ראו SUPPORTED_TYPES).
"""

import json
from pathlib import Path

from .generators.fields import SUPPORTED_TYPES

VALUE_KINDS = ("string", "number", "boolean", "ref")


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _require(errors, where, obj, keys):
    """בודק ש-obj הוא dict עם כל המפתחות הנדרשים."""
    if not isinstance(obj, dict):
        errors.append(f"{where}: צפוי אובייקט (dict), התקבל {type(obj).__name__}")
        return False
    ok = True
    for k in keys:
        if k not in obj:
            errors.append(f"{where}: חסר מפתח '{k}'")
            ok = False
    return ok


def _check_fields(errors, specs):
    if not isinstance(specs, list):
        errors.append("fields.json: צפויה רשימה")
        return
    for i, s in enumerate(specs):
        where = f"fields.json[{i}]"
        if not _require(errors, where, s, ("object", "name", "label", "type")):
            continue
        ftype = s["type"]
        if ftype not in SUPPORTED_TYPES:
            errors.append(f"{where}: סוג '{ftype}' לא נתמך (חוקיים: {', '.join(SUPPORTED_TYPES)})")
        if ftype == "Lookup" and "reference_to" not in s:
            errors.append(f"{where}: Lookup דורש 'reference_to'")
        if ftype == "Picklist" and not (s.get("picklist_values") or s.get("values")):
            errors.append(f"{where}: Picklist דורש 'picklist_values' או 'values'")


def _check_condition(errors, where, cond):
    if not isinstance(cond, (list, tuple)) or len(cond) != 3:
        errors.append(f"{where}: תנאי חייב להיות [left, operator, [kind, value]]")
        return
    _left, _op, right = cond
    if not isinstance(right, (list, tuple)) or len(right) != 2:
        errors.append(f"{where}: rightValue חייב להיות [kind, value]")
        return
    if right[0] not in VALUE_KINDS:
        errors.append(f"{where}: סוג ערך '{right[0]}' לא חוקי (חוקיים: {', '.join(VALUE_KINDS)})")


def _check_flows(errors, specs, filename):
    if not isinstance(specs, list):
        errors.append(f"{filename}: צפויה רשימה")
        return
    for i, f in enumerate(specs):
        where = f"{filename}[{i}]"
        if not _require(errors, where, f, ("name", "label", "object", "conditions", "logic")):
            continue
        kind = f.get("kind", "validation")
        if kind == "validation" and "error" not in f:
            errors.append(f"{where}: זרימת ולידציה דורשת 'error'")
        if kind == "action" and not (f.get("creates") or f.get("updates")):
            errors.append(f"{where}: זרימת פעולה דורשת 'creates' או 'updates'")
        if isinstance(f.get("conditions"), list):
            for j, c in enumerate(f["conditions"]):
                _check_condition(errors, f"{where}.conditions[{j}]", c)


def _check_home(errors, cfg):
    if not _require(errors, "app_home.json", cfg, ("flexipage", "app")):
        return
    _require(errors, "app_home.json.flexipage", cfg.get("flexipage"), ("name", "label"))
    _require(errors, "app_home.json.app", cfg.get("app"), ("name", "label", "tabs"))


def _check_dashboard(errors, cfg):
    _require(errors, "dashboard.json", cfg,
             ("reports", "dashboard", "report_folder", "dashboard_folder",
              "report_folder_label", "dashboard_folder_label"))


def _check_actions(errors, specs):
    if not isinstance(specs, list):
        errors.append("quick_actions.json: צפויה רשימה")
        return
    for i, s in enumerate(specs):
        _require(errors, f"quick_actions.json[{i}]", s, ("object", "name", "label", "set"))


def _check_layouts(errors, specs):
    if not isinstance(specs, list):
        errors.append("layouts.json: צפויה רשימה")
        return
    for i, s in enumerate(specs):
        _require(errors, f"layouts.json[{i}]", s, ("object", "sections"))


# ---------------------------------------------------------------------------
# ולידציה חוצת-קבצים: שלמות הפניות ברמת האובייקט
#
# הערה חשובה: fields.json הוא מלאי *חלקי* — הוא מצהיר רק על השדות ש-sftools
# פורס (Lookup/Checkbox וכו'), בעוד layouts/quick_actions מפנים לעשרות שדות
# שכבר קיימים ב-org. לכן בדיקת *קיום שדה* offline תייצר false-positives
# המוניים ואינה נעשית כאן (תלות השדות של זרימות נבדקת מול ה-org ב-cmd_flows).
# מה שכן בטוח ובעל-ערך: כל אובייקט שמופנים אליו חייב להיות מוצהר ב-objects.
# ---------------------------------------------------------------------------

def _obj_ref(errors, where, name, declared):
    """מאמת שאובייקט מותאם (__c) שמופנים אליו מוצהר ב-project.json.objects.
    אובייקטים סטנדרטיים (User, Account, standard-home) מדולגים — אינם מנוהלים
    בפרויקט."""
    if isinstance(name, str) and name.endswith("__c") and name not in declared:
        errors.append(f"{where}: מפנה לאובייקט '{name}' שלא מוצהר ב-project.json.objects")


def _iter_dicts(data):
    """מחזיר את איברי-ה-dict מתוך רשימה (מתעלם מאיברים פגומים — דווחו כבר)."""
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []


def _check_references(errors, project, loaded):
    """בדיקות חוצות-קבצים אחרי שכל קובץ אומת מבנית. `loaded` ממפה
    שם-קובץ → JSON טעון (רק קבצים שקיימים ונטענו בהצלחה)."""
    declared = set(project.get("objects", []) or [])

    # fields.json — אובייקט היעד, יעד ה-Lookup, וכפילויות (object, name)
    fields = loaded.get("fields.json")
    seen = {}
    for i, s in enumerate(_iter_dicts(fields)):
        where = f"fields.json[{i}]"
        _obj_ref(errors, where, s.get("object"), declared)
        if s.get("type") == "Lookup":
            _obj_ref(errors, f"{where} (reference_to)", s.get("reference_to"), declared)
        key = (s.get("object"), s.get("name"))
        if None not in key:
            if key in seen:
                errors.append(f"{where}: שדה כפול — '{key[1]}' על {key[0]} "
                              f"כבר הוגדר ב-fields.json[{seen[key]}]")
            else:
                seen[key] = i

    # flows — אובייקט הזרימה + אובייקטי היעד של creates
    for fname in ("flows_validations.json", "flows_actions.json"):
        for i, f in enumerate(_iter_dicts(loaded.get(fname))):
            _obj_ref(errors, f"{fname}[{i}]", f.get("object"), declared)
            for j, c in enumerate(_iter_dicts(f.get("creates"))):
                _obj_ref(errors, f"{fname}[{i}].creates[{j}]", c.get("object"), declared)

    # app_home.json — טאבים, create_tabs, lists, list_views
    home = loaded.get("app_home.json")
    if isinstance(home, dict):
        app = home.get("app") if isinstance(home.get("app"), dict) else {}
        for t in (app.get("tabs") or []):
            _obj_ref(errors, "app_home.json.app.tabs", t, declared)
        for i, ct in enumerate(_iter_dicts(app.get("create_tabs"))):
            _obj_ref(errors, f"app_home.json.app.create_tabs[{i}]", ct.get("name"), declared)
        flexi = home.get("flexipage") if isinstance(home.get("flexipage"), dict) else {}
        for i, lst in enumerate(_iter_dicts(flexi.get("lists"))):
            _obj_ref(errors, f"app_home.json.flexipage.lists[{i}]", lst.get("object"), declared)
        for i, lv in enumerate(_iter_dicts(home.get("list_views"))):
            _obj_ref(errors, f"app_home.json.list_views[{i}]", lv.get("object"), declared)

    # quick_actions.json / layouts.json — אובייקט אחד לכל פריט
    for fname in ("quick_actions.json", "layouts.json"):
        for i, s in enumerate(_iter_dicts(loaded.get(fname))):
            _obj_ref(errors, f"{fname}[{i}]", s.get("object"), declared)

    # dashboard.json — אובייקט של כל דוח
    dash = loaded.get("dashboard.json")
    if isinstance(dash, dict):
        for i, r in enumerate(_iter_dicts(dash.get("reports"))):
            _obj_ref(errors, f"dashboard.json.reports[{i}]", r.get("object"), declared)

    # project.json — debug_objects + smoke_tests (אובייקטים ולוגים)
    for o in (project.get("debug_objects") or []):
        _obj_ref(errors, "project.json.debug_objects", o, declared)
    for i, t in enumerate(_iter_dicts(project.get("smoke_tests"))):
        fr = t.get("find_record") if isinstance(t.get("find_record"), dict) else {}
        _obj_ref(errors, f"project.json.smoke_tests[{i}].find_record", fr.get("object"), declared)
        el = t.get("expect_log") if isinstance(t.get("expect_log"), dict) else {}
        _obj_ref(errors, f"project.json.smoke_tests[{i}].expect_log", el.get("object"), declared)


def validate_project_config(project_dir):
    """מחזיר רשימת שגיאות קונפיג (ריקה = הכל תקין). קבצים אופציונליים
    שלא קיימים מדולגים. project.json חובה."""
    p = Path(project_dir)
    errors = []

    proj_path = p / "project.json"
    if not proj_path.exists():
        return [f"{proj_path}: חסר project.json"]
    project = _load(proj_path)
    if _require(errors, "project.json", project, ("name", "objects")):
        if not isinstance(project.get("objects"), list) or not project["objects"]:
            errors.append("project.json: 'objects' חייב להיות רשימה לא-ריקה")

    checks = {
        "fields.json": _check_fields,
        "flows_validations.json": lambda e, d: _check_flows(e, d, "flows_validations.json"),
        "flows_actions.json": lambda e, d: _check_flows(e, d, "flows_actions.json"),
        "app_home.json": _check_home,
        "dashboard.json": _check_dashboard,
        "quick_actions.json": _check_actions,
        "layouts.json": _check_layouts,
    }
    # fields חובה; השאר אופציונליים
    loaded = {}
    for filename, check in checks.items():
        path = p / filename
        if not path.exists():
            if filename == "fields.json":
                errors.append("fields.json: חסר (נדרש)")
            continue
        try:
            data = _load(path)
        except json.JSONDecodeError as e:
            errors.append(f"{filename}: JSON לא תקין — {e}")
            continue
        loaded[filename] = data
        check(errors, data)

    # בדיקות חוצות-קבצים — אחרי שכל קובץ אומת מבנית
    _check_references(errors, project, loaded)

    return errors
