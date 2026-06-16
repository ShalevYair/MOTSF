"""
sftools.commands — מימוש הפקודות של ה-CLI + ה-helpers המשותפים.

מופרד מ-`sftools.cli` (שהוא דק: argparse + dispatch בלבד) כדי:
  * להפריד את נקודת הכניסה ממימוש הפקודות (תחזוקה),
  * לבודד את הקוד הטהור/offline (`cmd_validate`, `load_flow_specs`,
    `setup_steps`, `api_version`) שניתן לבדוק בלי org.

כל פרויקט מוגדר בתיקייה משלו (ברירת מחדל: projects/motsf) עם קבצי JSON.
"""

import json
import sys
from pathlib import Path

from sftools.client import soql_quote
from sftools.deploy import deploy_and_wait, warn_silent_failures, build_zip, package_xml
from sftools.inventory import real_fields, visible_fields, field_types
from sftools.fls import ensure_permission_set, profile_permission_set_id, grant_fls
from sftools.generators.fields import build_fields_package
from sftools.generators.flows import build_flows_package, verify_flows
from sftools.generators.app import build_home_packages_split
from sftools.generators.layouts import layout_xml
from sftools.generators.reports import build_reports_dashboard_package
from sftools.seed import run_seed


# ---------------------------------------------------------------------------
# helpers משותפים (חלקם טהורים — נבדקים offline)
# ---------------------------------------------------------------------------

def load_project(project_dir):
    p = Path(project_dir)
    project = json.loads((p / "project.json").read_text(encoding="utf-8"))
    project["_dir"] = p
    return project


def load_json(project, filename):
    path = project["_dir"] / filename
    if not path.exists():
        sys.exit(f"❌ {path} לא קיים")
    return json.loads(path.read_text(encoding="utf-8"))


def api_version(project):
    """גרסת ה-API של הפרויקט — מ-project.json (ברירת מחדל 60.0).
    משורשרת לכל הגנרטורים ול-SfClient כדי שלא תהיה קשיחה בקוד."""
    return project.get("api_version", "60.0")


def header(text):
    print("\n" + "=" * 60)
    print(text)
    print("=" * 60)


# ---------------------------------------------------------------------------
# פקודות
# ---------------------------------------------------------------------------

def cmd_inspect(client, project):
    header("🔎  מלאי אמיתי (Tooling) מול נראה (describe)")
    objects = project["objects"]
    inv = real_fields(client, objects)
    for obj in objects:
        fields = inv[obj]
        if fields is None:
            print(f"  ❌ {obj:<40} הישות לא קיימת")
            continue
        visible = visible_fields(client, obj) or set()
        hidden = fields - visible
        mark = "✅" if not hidden else "⚠️ "
        print(f"  {mark} {obj:<40} {len(fields)} שדות, {len(hidden)} מוסתרים (FLS)")
        for h in sorted(hidden):
            print(f"        🙈 {h}")


def cmd_fields(client, project):
    objects = project["objects"]
    field_specs = load_json(project, "fields.json")

    header("🔎  שלב 1: מלאי שדות אמיתי (Tooling API — עוקף FLS)")
    inv = real_fields(client, objects)
    missing_objects = [o for o, f in inv.items() if f is None]
    for obj in missing_objects:
        print(f"  ⚠️  הישות {obj} לא קיימת ב-org")
    missing = [s for s in field_specs
               if inv.get(s["object"]) is not None and s["name"] not in inv[s["object"]]]
    # שדות עם "update": true נפרסים תמיד — לעדכון הגדרה של שדה קיים (כמו ברירת מחדל)
    updates = [s for s in field_specs
               if s.get("update") and inv.get(s["object"]) is not None
               and s["name"] in inv[s["object"]]]
    print(f"  📊 {len(field_specs) - len(missing)} שדות כבר קיימים, {len(missing)} חסרים, "
          f"{len(updates)} מסומנים לעדכון")

    to_deploy = missing + updates
    if to_deploy:
        header(f"🚀  שלב 2: Deploy {len(to_deploy)} שדות (Metadata ZIP)")
        ok, _ = deploy_and_wait(client, build_fields_package(to_deploy, api_version(project)))
        warn_silent_failures(client, {
            "CustomField": [f"{s['object']}.{s['name']}" for s in to_deploy]
        })
        inv = real_fields(client, objects)
    else:
        print("\n🚀  שלב 2: אין שדות חסרים לפריסה — מדלג")

    header("🔓  שלב 3: FLS — הענקת הרשאות שדה")
    ps_cfg = project.get("permission_set", {})
    cfg = client._cfg if hasattr(client, "_cfg") else {}
    ps_id = ensure_permission_set(
        client, ps_cfg.get("name", "Project_Full"), ps_cfg.get("label", "Project Full Access"),
        objects=objects, assign_to_username=cfg.get("username"))
    if ps_id:
        grant_fls(client, ps_id, f"Permission Set {ps_cfg.get('name')}", inv)
    admin_profile = project.get("admin_profile", "System Administrator")
    admin_ps = profile_permission_set_id(client, admin_profile)
    if admin_ps:
        grant_fls(client, admin_ps, f"פרופיל {admin_profile}", inv)
    else:
        print(f"  ⚠️  לא נמצא Permission Set של הפרופיל {admin_profile}")

    header("🧪  שלב 4: אימות סופי (REST describe)")
    all_ok = True
    by_obj = {}
    for s in field_specs:
        by_obj.setdefault(s["object"], set()).add(s["name"])
    for obj, expected in sorted(by_obj.items()):
        visible = visible_fields(client, obj)
        if visible is None:
            print(f"  ❌ {obj:<40} describe נכשל")
            all_ok = False
            continue
        missing_vis = expected - visible
        mark = "✅" if not missing_vis else "❌"
        print(f"  {mark} {obj:<40} {len(expected - missing_vis)}/{len(expected)}")
        for m in sorted(missing_vis):
            print(f"      ❌ חסר: {m}")
            all_ok = False
    return all_ok


def load_flow_specs(project):
    """טוען את זרימות הוולידציה + הפעולה וממיר את ה-JSON (רשימות) ל-tuples
    שהמחולל מצפה להם ב-conditions / values. משותף ל-cmd_flows ול-cmd_validate."""
    flow_specs = load_json(project, "flows_validations.json")
    actions_path = project["_dir"] / "flows_actions.json"
    if actions_path.exists():
        flow_specs += json.loads(actions_path.read_text(encoding="utf-8"))
    # JSON מחזיר רשימות — המחולל מצפה ל-tuples באיברי conditions ו-values
    for f in flow_specs:
        f["conditions"] = [(c[0], c[1], (c[2][0], c[2][1])) for c in f["conditions"]]
        for create in f.get("creates", []):
            create["fields"] = {k: (v[0], v[1]) for k, v in create["fields"].items()}
        if f.get("updates"):
            f["updates"] = {k: (v[0], v[1]) for k, v in f["updates"].items()}
    return flow_specs


def cmd_flows(client, project):
    flow_specs = load_flow_specs(project)

    header("🔎  בדיקה מוקדמת: שדות שהזרימות תלויות בהם")
    needed = {}
    for f in flow_specs:
        for (left, _op, right) in f["conditions"]:
            for ref in [left] + ([right[1]] if right[0] == "ref" else []):
                if not ref.startswith("$Record."):
                    continue
                # $Record.A__r.B__c — בודקים רק את השדה הראשון בשרשרת על ישות הזרימה
                first = ref.replace("$Record.", "").split(".")[0]
                field = first.replace("__r", "__c")
                if field != "Id":
                    needed.setdefault(f["object"], set()).add(field)
        for field in f.get("updates", {}):
            needed.setdefault(f["object"], set()).add(field)
        for create in f.get("creates", []):
            for field in create["fields"]:
                needed.setdefault(create["object"], set()).add(field)
    inv = real_fields(client, list(needed))
    missing = []
    for obj, fields in needed.items():
        existing = inv.get(obj) or set()
        missing += [f"{obj}.{fld}" for fld in sorted(fields - existing)]
    if missing:
        print("  ❌ שדות חסרים — הרץ קודם: python sf.py fields")
        for m in missing:
            print(f"     • {m}")
        return False
    print("  ✅ כל השדות הנדרשים קיימים")

    header(f"🚀  Deploy {len(flow_specs)} זרימות (ולידציות + פעולות)")
    success, errors = deploy_and_wait(client, build_flows_package(flow_specs, api_version(project)))
    warn_silent_failures(client, {"Flow": [f["name"] for f in flow_specs]})
    if any("active" in msg.lower() for _, msg in errors):
        print("\n  💡 אם השגיאה על Flow פעיל: Setup → Process Automation Settings →")
        print("     'Deploy processes and flows as active' והרץ שוב.")

    header("🧪  אימות (Tooling — FlowDefinition)")
    return verify_flows(client, [f["name"] for f in flow_specs])


def cmd_home(client, project):
    cfg = load_json(project, "app_home.json")
    infra_files, app_files = build_home_packages_split(cfg, api_version(project))

    header(f"🏠  שלב א: טאבים + List Views + עמוד הבית ({cfg['flexipage']['name']})")
    ok1, errors1 = deploy_and_wait(client, infra_files)
    if not ok1 or errors1:
        print("\n  ⚠️  שלב א לא הושלם — ראה שגיאות למעלה.")
        return False

    header(f"🏠  שלב ב: שיוך עמוד הבית לאפליקציה ({cfg['app']['name']})")
    ok2, errors2 = deploy_and_wait(client, app_files)
    if ok2 and not errors2:
        print(f"\n  🎉 האפליקציה '{cfg['app']['name']}' נפרסה!")
        print("     ⚠️  שיוך עמוד הבית (FlexiPage כ-App Default) ושייכות האפליקציה")
        print("        לפרופיל הם צעדים ידניים חד-פעמיים — ראו MANUAL_STEPS.md.")
        return True
    if any("not a valid override" in msg for _, msg in errors2):
        # מגבלה ידועה: actionOverride על standard-home לא עובר ב-API, אבל
        # השיוך כבר פעיל מההפעלה הידנית — תוכן העמוד עודכן בשלב א ותקין
        print("\n  💡 שגיאת ה-override ידועה ולא מזיקה — השיוך לאפליקציה כבר פעיל ב-org.")
        print("     תוכן העמוד עודכן בהצלחה בשלב א. רענן את הדפדפן (Ctrl+F5).")
        return True
    print("\n  ⚠️  שלב ב לא הושלם — ראה שגיאות למעלה.")
    return False


def cmd_seed(client, project):
    records = load_json(project, "seed.json")
    header(f"🌱  יצירת {len(records)} רשומות דמו")
    created, skipped, failures = run_seed(client, records)
    return not failures


def cmd_dashboard(client, project):
    cfg_data = load_json(project, "dashboard.json")
    running_user = project["_cfg"]["username"]

    header("📁  שלב א: יצירת תיקיות (ReportFolder + DashboardFolder)")
    from sftools.generators.reports import report_folder_xml, dashboard_folder_xml
    from sftools.deploy import package_xml as build_pkg

    # תיקיות נפרסות כ-member של Report/Dashboard עם קובץ <Folder>-meta.xml —
    # אין טיפוס ReportFolder/DashboardFolder ב-package.xml (אומת בהרצה 2026-06-11)
    rf = cfg_data["report_folder"]
    df = cfg_data["dashboard_folder"]
    folder_files = {
        f"reports/{rf}-meta.xml": report_folder_xml(rf, cfg_data["report_folder_label"]),
        f"dashboards/{df}-meta.xml": dashboard_folder_xml(df, cfg_data["dashboard_folder_label"]),
        "package.xml": build_pkg({"Report": [rf], "Dashboard": [df]}, api_version(project)),
    }
    ok1, _ = deploy_and_wait(client, folder_files)
    if not ok1:
        print("  ⚠️  יצירת תיקיות נכשלה — ממשיך בכל זאת")

    # בדיקה מוקדמת: ה-report type של custom object הוא CustomEntity$Obj__c
    # וקיים רק אם Reports מאופשר על הישות. בלי הבדיקה — deploy ייכשל שוב ושוב.
    header("🔎  שלב ב: בדיקה מוקדמת — report types זמינים")
    from sftools.generators.reports import report_type_name
    needed_types = {report_type_name(s["object"]) for s in cfg_data["reports"]}
    available = client.analytics_report_types()
    if available is None:
        print("  ⚠️  לא ניתן לשלוף את רשימת ה-report types — ממשיך בלי בדיקה")
    else:
        missing = sorted(needed_types - available)
        if missing:
            print("  ❌ report types חסרים ב-org — Reports כנראה לא מאופשר על הישות:")
            for m in missing:
                obj = m.split("$", 1)[-1]
                print(f"     • {m}")
                hints = sorted(t for t in available if obj.replace("__c", "") in t)
                for h in hints[:3]:
                    print(f"       (קיים דומה: {h})")
            print("  💡 Setup → Object Manager → הישות → Edit → Allow Reports, והרץ שוב.")
            print("  ⛔ עוצר כאן בלי לנסות Deploy — כדי לא להיכנס ללופ כשלונות.")
            return False
        print(f"  ✅ כל {len(needed_types)} ה-report types קיימים")

    header(f"📊  שלב ג: Deploy {len(cfg_data['reports'])} דוחות + דשבורד")
    files = build_reports_dashboard_package(
        cfg_data["reports"],
        cfg_data["dashboard"],
        running_user,
        rf, df,
        api_version(project),
    )
    ok2, errors = deploy_and_wait(client, files)
    if ok2 and not errors:
        print("\n  🎉 הדשבורד מוכן! חפש 'מרכז בקרה' ב-App Launcher → Dashboards.")
        return True
    print("\n  ⚠️  ראה שגיאות למעלה.")
    return False


def cmd_actions(client, project):
    """פריסת Quick Actions (כפתורים אמיתיים) ואז Layouts כדי שיופיעו בעמוד."""
    from sftools.generators.quickactions import build_actions_package
    specs = load_json(project, "quick_actions.json")

    header(f"🔘  Deploy {len(specs)} Quick Actions")
    ok, errors = deploy_and_wait(client, build_actions_package(specs, api_version(project)))
    if not ok or errors:
        print("\n  ⚠️  פריסת ה-Actions נכשלה — Layouts לא נפרסים.")
        return False

    # הכפתורים מופיעים רק אחרי שה-Layout מכיל platformActionList
    return cmd_layouts(client, project)


def cmd_layouts(client, project):
    from sftools.deploy import package_xml as build_package_xml
    specs = load_json(project, "layouts.json")

    header("🔎  איתור שמות ה-Layouts הקיימים (Tooling)")
    files, members = {}, []
    for spec in specs:
        obj = spec["object"]
        ents = client.tooling_query(
            f"SELECT DurableId FROM EntityDefinition WHERE QualifiedApiName = '{obj}'")
        if not ents:
            print(f"  ⚠️  {obj}: הישות לא קיימת — מדלג")
            continue
        lays = client.tooling_query(
            f"SELECT Name FROM Layout WHERE TableEnumOrId = '{ents[0]['DurableId']}'")
        if not lays:
            print(f"  ⚠️  {obj}: לא נמצא Layout — מדלג")
            continue
        # פורסים לכל ה-Layouts של הישות — לא ידוע איזה מהם משויך לפרופיל
        for lay in lays:
            layout_name = lay["Name"]
            full = f"{obj}-{layout_name}"
            print(f"  ✅ {obj}: '{layout_name}'")
            members.append(full)
            files[f"layouts/{full}.layout"] = layout_xml(spec)

    if not files:
        print("  ❌ אין Layouts לפריסה")
        return False
    files["package.xml"] = build_package_xml({"Layout": members}, api_version(project))

    header(f"🚀  Deploy {len(members)} Page Layouts")
    ok, errors = deploy_and_wait(client, files)
    if ok and not errors:
        print("\n  🎉 מסכי הרשומות מסודרים! רענן את הדפדפן.")
        return True
    print("\n  ⚠️  ראה שגיאות למעלה.")
    return False


RETRIEVE_EXAMPLES = """שימוש: python sf.py retrieve Type:Member [Type:Member ...] [--out DIR]
דוגמאות:
  python sf.py retrieve FlexiPage:MOTSF_Home
  python sf.py retrieve Dashboard:MOTSF_Dashboards/MOTSF_Control_Center
  python sf.py retrieve CustomObject:Request__c Flow:Submit_Request
  python sf.py retrieve "Flow:*"          (כל הזרימות)
  python sf.py retrieve "Layout:*"        (כל ה-Layouts)"""


def cmd_retrieve(client, project, items, out_dir="retrieved"):
    """משיכת מטאדאטה מה-org — לראות איך Salesforce באמת מקודד רכיב."""
    from sftools.retrieve import retrieve_and_wait

    if not items:
        print(RETRIEVE_EXAMPLES)
        return False
    types = {}
    for item in items:
        if ":" not in item:
            sys.exit(f"❌ פורמט: Type:Member (קיבלתי: {item})\n\n{RETRIEVE_EXAMPLES}")
        t, m = item.split(":", 1)
        types.setdefault(t, []).append(m)

    header(f"📥  Retrieve: {', '.join(f'{t} ({len(m)})' for t, m in types.items())}")
    files, _messages = retrieve_and_wait(client, types)
    if files is None:
        return False

    out = Path(out_dir)
    content_files = {p: c for p, c in files.items() if p != "package.xml"}
    for path, content in sorted(content_files.items()):
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        print(f"  💾 {target} ({len(content)} תווים)")
    if not content_files:
        print("  ⚠️  לא הוחזרו קבצים — בדוק שהשם והטיפוס נכונים (member רגיש לאותיות)")
        return False
    # שימוש נפוץ: רכיב אחד כדי לראות את הקידוד — מדפיסים ישר למסך
    if len(content_files) == 1:
        path, content = next(iter(content_files.items()))
        print(f"\n===== {path} =====")
        print(content)
    return True


def cmd_debug_fields(client, project):
    """מציג את טיפוסי השדות של אובייקטים דרך Tooling API — לאבחון.
    האובייקטים נקראים מ-project.json תחת המפתח debug_objects (או objects כברירת מחדל)."""
    log_objects = project.get("debug_objects", project["objects"])
    for obj in log_objects:
        types = field_types(client, obj)
        if not types:
            print(f"  ⚠️  {obj}: לא נמצא")
            continue
        print(f"\n  {obj}:")
        for field, dtype in sorted(types.items()):
            print(f"    {field:<45} {dtype}")
        # עבור שדות Picklist — מציג את הערכים המוגדרים
        desc = client.describe(obj)
        if desc:
            for f in desc.get("fields", []):
                if f.get("type") == "picklist" and f["name"] in types:
                    vals = [v["value"] for v in f.get("picklistValues", [])]
                    if vals:
                        print(f"    ↳ {f['name']} ערכים: {vals}")


def cmd_test(client, project):
    """בדיקת end-to-end לזרימות: מפעיל שדה-כפתור, מחכה לתוצאה, מאמת לוגים, מאפס.

    smoke_tests ב-project.json — לדוגמה:
    [
      {
        "name":         "הגשת בקשה",
        "find_record":  {"object": "Request__c", "where": "Name = 'X'"},
        "trigger_field": "SubmitButton__c",
        "expect_field": "StatusCd__c",
        "expect_value": "נקלטה",
        "expect_log":   {"object": "RequestLog__c", "link_field": "RequestId__c"}
      }
    ]
    """
    import time
    import requests as _req

    tests = project.get("smoke_tests")
    if not tests:
        print("  ⚠️  אין smoke_tests מוגדרים ב-project.json")
        return False

    header(f"🧪  {len(tests)} בדיקות end-to-end")
    all_ok = True

    for t in tests:
        name = t["name"]
        print(f"\n  🔬 {name}")

        # מוצא את הרשומה
        q = t["find_record"]
        rows = client.soql(f"SELECT Id FROM {q['object']} WHERE {q['where']} LIMIT 1")
        if not rows:
            print(f"     ❌ לא נמצאה רשומה: {q['object']} WHERE {q['where']}")
            all_ok = False
            continue
        rid = rows[0]["Id"]
        obj = q["object"]
        print(f"     📌 {obj} / {rid}")

        # מפעיל את הכפתור
        trigger = t["trigger_field"]
        patch_r = _req.patch(
            f"{client.api}/sobjects/{obj}/{rid}",
            headers=client.headers,
            json={trigger: True},
            timeout=30,
        )
        if patch_r.status_code not in (200, 204):
            print(f"     ❌ עדכון {trigger}=true נכשל: {patch_r.text[:200]}")
            all_ok = False
            continue
        print(f"     ✅ {trigger} = true")

        # מחכה לתוצאה (עד 15 שניות, polling כל 3 שניות)
        expect_field = t.get("expect_field")
        expect_value = t.get("expect_value")
        found_value = None
        if expect_field:
            for _ in range(5):
                time.sleep(3)
                rows2 = client.soql(
                    f"SELECT {expect_field} FROM {obj} WHERE Id = '{soql_quote(rid)}'")
                found_value = rows2[0].get(expect_field) if rows2 else None
                if str(found_value) == str(expect_value):
                    break
            if str(found_value) == str(expect_value):
                print(f"     ✅ {expect_field} = '{found_value}'")
            else:
                print(f"     ❌ {expect_field}: ציפינו '{expect_value}', קיבלנו '{found_value}'")
                all_ok = False

        # בודק שנוצר לוג
        expect_log = t.get("expect_log")
        if expect_log:
            log_obj = expect_log["object"]
            link = expect_log["link_field"]
            logs = client.soql(
                f"SELECT Id FROM {log_obj} WHERE {link} = '{soql_quote(rid)}' "
                "ORDER BY CreatedDate DESC LIMIT 1"
            )
            if logs:
                print(f"     ✅ לוג נוצר: {log_obj} ({logs[0]['Id']})")
            else:
                print(f"     ❌ לא נוצר לוג ב-{log_obj}")
                all_ok = False

        # איפוס ידני — אם הוגדר reset_fields (לרוב הזרימה מאפסת בעצמה)
        reset = t.get("reset_fields")
        if reset:
            _req.patch(f"{client.api}/sobjects/{obj}/{rid}",
                       headers=client.headers, json=reset, timeout=30)
            print(f"     🔄 אופס: {list(reset.keys())}")

    print(f"\n  {'✅ כל הבדיקות עברו' if all_ok else '❌ יש כשלים — ראה פרטים למעלה'}")
    return all_ok


def cmd_validate(project):
    """dry-run offline: מריץ את כל הגנרטורים על קבצי ה-JSON של הפרויקט,
    בלי org ובלי jwt_login, ומאמת שכל קובץ XML שנוצר תקין (well-formed).

    מחזיר True אם הכל ירוק. קבצים שלא קיימים (למשל dashboard בפרויקט
    מינימלי) מדולגים ברוך — לא נחשבים כשל."""
    from xml.dom.minidom import parseString
    from sftools.generators.fields import build_fields_package
    from sftools.generators.flows import build_flows_package
    from sftools.generators.app import build_home_packages_split
    from sftools.generators.reports import build_reports_dashboard_package
    from sftools.generators.quickactions import build_actions_package
    from sftools.generators.layouts import layout_xml
    from sftools.deploy import package_xml
    from sftools.config import validate_project_config

    header(f"🔍  Validate (offline) — {project['name']}")
    all_ok = True

    # שלב 0: סכמת JSON — שגיאות מבנה מקבלות הודעה ברורה לפני שהגנרטורים רצים
    schema_errors = validate_project_config(project["_dir"])
    if schema_errors:
        all_ok = False
        print(f"  ❌ סכמה: {len(schema_errors)} שגיאות קונפיג")
        for e in schema_errors:
            print(f"       {e}")
    else:
        print("  ✅ סכמה: כל קבצי ה-JSON תקינים מבנית")

    def check_files(label, files):
        """מאמת ש-files (dict נתיב→XML) תקינים. package.xml + כל קובץ .xml."""
        nonlocal all_ok
        bad = []
        for path, content in files.items():
            if not str(content).lstrip().startswith("<"):
                continue  # base64/לא-XML — לא רלוונטי
            try:
                parseString(content)
            except Exception as e:  # noqa: BLE001 — רוצים לתפוס כל שגיאת parse
                bad.append(f"{path}: {e}")
        if bad:
            all_ok = False
            print(f"  ❌ {label}: {len(bad)} קבצים לא תקינים")
            for b in bad:
                print(f"       {b}")
        else:
            print(f"  ✅ {label}: {len(files)} קבצים תקינים")

    def run(label, builder):
        """מריץ builder() עם טיפול בקובץ חסר / שגיאת גנרטור."""
        nonlocal all_ok
        try:
            files = builder()
        except FileNotFoundError:
            print(f"  ⏭️  {label}: אין קובץ — מדלג")
            return
        except SystemExit:  # load_json קורא ל-sys.exit על קובץ חסר
            print(f"  ⏭️  {label}: אין קובץ — מדלג")
            return
        except Exception as e:  # noqa: BLE001 — מדווחים כל שגיאת גנרטור כ-FAIL
            all_ok = False
            print(f"  ❌ {label}: {type(e).__name__}: {e}")
            return
        check_files(label, files)

    def opt(filename):
        """טוען JSON אם הקובץ קיים, אחרת FileNotFoundError (→ דילוג רך)."""
        path = project["_dir"] / filename
        if not path.exists():
            raise FileNotFoundError(filename)
        return json.loads(path.read_text(encoding="utf-8"))

    av = api_version(project)
    def _home_files():
        infra, app = build_home_packages_split(opt("app_home.json"), av)
        return {**infra, **app}

    run("fields", lambda: build_fields_package(opt("fields.json"), av))
    run("flows", lambda: build_flows_package(load_flow_specs(project), av))
    run("home", _home_files)

    def _dashboard_files():
        d = opt("dashboard.json")
        return build_reports_dashboard_package(
            d["reports"], d["dashboard"], "validate_user",
            d["report_folder"], d["dashboard_folder"], av)
    run("dashboard", _dashboard_files)

    run("actions", lambda: build_actions_package(opt("quick_actions.json"), av))

    def _layout_files():
        specs = opt("layouts.json")
        files = {f"layouts/{s['object']}.layout": layout_xml(s) for s in specs}
        files["package.xml"] = package_xml({"Layout": [s["object"] for s in specs]}, av)
        return files
    run("layouts", _layout_files)

    print(f"\n  {'✅ הכל תקין' if all_ok else '❌ יש בעיות — ראה למעלה'}")
    return all_ok


# ---------------------------------------------------------------------------
# diff — drift: מה ב-JSON של הפרויקט עדיין לא קיים/לא פעיל ב-org
# ---------------------------------------------------------------------------

def field_drift(field_specs, inv):
    """מצליב את שדות ה-JSON מול מלאי ה-org (Tooling). פונקציה טהורה — נבדקת
    offline. מחזיר {object: {object_missing, missing, present}} לפי שם אובייקט.

    inv = {object: set(שמות שדות אמיתיים)} כפי שמחזיר inventory.real_fields;
    ערך None לאובייקט = הישות לא קיימת ב-org. מודע לכך ש-fields.json הוא מלאי
    *חלקי* — לכן מדווח רק על שדות-JSON-שחסרים-ב-org (drift לפריסה), לא על שדות
    org שאינם ב-JSON (אלה צפויים ולא רלוונטיים לתמונת ה-drift)."""
    by_obj = {}
    for s in field_specs:
        by_obj.setdefault(s["object"], set()).add(s["name"])
    out = {}
    for obj in sorted(by_obj):
        expected = by_obj[obj]
        real = inv.get(obj)
        if real is None:
            out[obj] = {"object_missing": True, "missing": sorted(expected), "present": []}
        else:
            out[obj] = {
                "object_missing": False,
                "missing": sorted(expected - real),
                "present": sorted(expected & real),
            }
    return out


def flow_drift(flow_specs, org_flows):
    """מצליב את שמות הזרימות ב-JSON מול ה-org. פונקציה טהורה — נבדקת offline.

    org_flows = {DeveloperName: is_active(bool)} כפי שנגזר מ-FlowDefinition.
    מחזיר {missing, inactive, present} — missing = לא קיים ב-org כלל,
    inactive = קיים אך ללא גרסה פעילה (Draft), present = קיים ופעיל."""
    names = [f["name"] for f in flow_specs]
    missing = [n for n in names if n not in org_flows]
    inactive = [n for n in names if n in org_flows and not org_flows[n]]
    present = [n for n in names if org_flows.get(n)]
    return {"missing": missing, "inactive": inactive, "present": present}


def diff_in_sync(fdrift, flodrift):
    """True אם אין שום drift — כל השדות קיימים וכל הזרימות פעילות. טהורה."""
    fields_ok = all(not d["object_missing"] and not d["missing"] for d in fdrift.values())
    flows_ok = not flodrift["missing"] and not flodrift["inactive"]
    return fields_ok and flows_ok


def cmd_diff(client, project):
    """מציג drift: מה שמוגדר ב-JSON של הפרויקט אך עדיין חסר/לא-פעיל ב-org —
    *לפני* deploy. בונה על inventory.real_fields ועל FlowDefinition (Tooling).
    מחזיר True אם הפרויקט מסונכרן (אין drift), אחרת False."""
    objects = project["objects"]

    header("🔀  Diff — JSON של הפרויקט מול ה-org")

    # שדות
    field_specs = load_json(project, "fields.json")
    inv = real_fields(client, objects)
    fdrift = field_drift(field_specs, inv)
    print("\n  שדות (fields.json מול Tooling):")
    for obj, d in fdrift.items():
        if d["object_missing"]:
            print(f"  ❌ {obj:<40} הישות לא קיימת ב-org ({len(d['missing'])} שדות ב-JSON)")
            continue
        if d["missing"]:
            print(f"  ⚠️  {obj:<40} {len(d['missing'])} חסרים ב-org, {len(d['present'])} תואמים")
            for m in d["missing"]:
                print(f"        ➕ חסר ב-org: {m}")
        else:
            print(f"  ✅ {obj:<40} כל {len(d['present'])} השדות קיימים")

    # זרימות
    flow_specs = load_flow_specs(project)
    flow_names = [f["name"] for f in flow_specs]
    org_flows = {}
    if flow_names:
        names_in = ",".join(f"'{n}'" for n in flow_names)
        recs = client.tooling_query(
            "SELECT DeveloperName, ActiveVersionId FROM FlowDefinition "
            f"WHERE DeveloperName IN ({names_in})") or []
        org_flows = {r["DeveloperName"]: bool(r.get("ActiveVersionId")) for r in recs}
    flodrift = flow_drift(flow_specs, org_flows)
    print("\n  זרימות (flows מול FlowDefinition):")
    print(f"  ✅ {len(flodrift['present'])} פעילות, "
          f"⚠️  {len(flodrift['inactive'])} לא-פעילות, "
          f"❌ {len(flodrift['missing'])} חסרות")
    for n in flodrift["missing"]:
        print(f"        ➕ חסרה ב-org: {n}")
    for n in flodrift["inactive"]:
        print(f"        💤 קיימת אך לא פעילה (Draft): {n}")

    in_sync = diff_in_sync(fdrift, flodrift)
    msg = ("✅ אין drift — הפרויקט מסונכרן עם ה-org" if in_sync
           else "⚠️  יש drift — הרץ setup/fields/flows כדי לסנכרן")
    print(f"\n  {msg}")
    return in_sync


# ---------------------------------------------------------------------------
# objects — יצירת Custom Objects חסרים ב-org דרך Metadata API
# ---------------------------------------------------------------------------

def _object_xml(api_name, label, plural_label, sharing_model="ReadWrite"):
    """מחולל CustomObject XML למינימום הדרוש ליצירת אובייקט."""
    name_label = label  # שדה Name יקבל את תווית האובייקט
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">
    <label>{label}</label>
    <pluralLabel>{plural_label}</pluralLabel>
    <nameField>
        <label>{name_label} שם</label>
        <type>Text</type>
    </nameField>
    <deploymentStatus>Deployed</deploymentStatus>
    <sharingModel>{sharing_model}</sharingModel>
</CustomObject>"""


def _infer_label(api_name):
    """גזירת תווית מ-API name: 'RegistrationOrder__c' → 'Registration Order'."""
    return api_name.replace("__c", "").replace("_", " ").strip()


def cmd_objects(client, project):
    """יוצר Custom Objects חסרים ב-org דרך Metadata ZIP deploy."""
    objects = project["objects"]
    object_meta = project.get("object_labels", {})

    header("🔎  בדיקת אובייקטים קיימים ב-org")
    inv = real_fields(client, objects)
    missing_objects = [o for o in objects if inv.get(o) is None and o.endswith("__c")]
    existing = [o for o in objects if inv.get(o) is not None]
    print(f"  ✅ {len(existing)} אובייקטים קיימים, ❌ {len(missing_objects)} חסרים")
    for o in missing_objects:
        print(f"     ➕ חסר: {o}")

    if not missing_objects:
        print("\n  כל האובייקטים קיימים — אין מה ליצור.")
        return True

    header(f"🚀  יוצר {len(missing_objects)} אובייקטים חסרים (Metadata ZIP)")
    files = {}
    members = []
    for obj in missing_objects:
        meta = object_meta.get(obj, {})
        label = meta.get("label", _infer_label(obj))
        plural = meta.get("plural", label + "s")
        sharing = meta.get("sharing_model", "ReadWrite")
        xml = _object_xml(obj, label, plural, sharing)
        # MDAPI format: objects/ObjectName__c.object (ללא תת-תיקייה, ללא -meta.xml)
        # ה-member ב-package.xml חייב להיות זהה לשם הקובץ — כולל __c
        files[f"objects/{obj}.object"] = xml
        members.append(obj)
        print(f"  📦 {obj} → {label} / {plural}")

    files["package.xml"] = package_xml({"CustomObject": members},
                                        api_version=str(api_version(project)))

    ok, _ = deploy_and_wait(client, files)
    if ok:
        warn_silent_failures(client, {"CustomObject": members})
        print(f"\n  ✅ {len(missing_objects)} אובייקטים נוצרו")
    else:
        print(f"\n  ❌ Deploy נכשל — בדוק שגיאות למעלה")
    return ok


# ---------------------------------------------------------------------------
# setup — bootstrap: מקים פרויקט שלם מ-JSON בפקודה אחת
# ---------------------------------------------------------------------------

# רצף ההקמה המלא: (label, קובץ-קלט, פונקציה). צעד רץ רק אם קובץ הקלט שלו
# קיים — כך פרויקט מינימלי (כמו demo, בלי dashboard/actions) מדלג ברוך.
# הסדר חשוב: שדות → זרימות → עמוד בית → Actions+Layouts → דשבורד → דמו.
SETUP_SEQUENCE = [
    ("אובייקטים (objects)", "project.json", cmd_objects),
    ("שדות (fields)", "fields.json", cmd_fields),
    ("זרימות (flows)", "flows_validations.json", cmd_flows),
    ("עמוד בית (home)", "app_home.json", cmd_home),
    ("Quick Actions + Layouts", "quick_actions.json", cmd_actions),
    ("דשבורד (dashboard)", "dashboard.json", cmd_dashboard),
    ("רשומות דמו (seed)", "seed.json", cmd_seed),
]


def setup_steps(project):
    """הצעדים שירוצו ב-setup עבור הפרויקט — רק אלה שקובץ הקלט שלהם קיים.
    מחזיר רשימת (label, func) בסדר הביצוע. פונקציה טהורה — נוחה לבדיקה offline."""
    return [(label, func) for label, fname, func in SETUP_SEQUENCE
            if (project["_dir"] / fname).exists()]


def cmd_setup(client, project):
    """bootstrap: מקים פרויקט שלם מ-JSON בפקודה אחת. מריץ את כל הצעדים
    שקובץ הקלט שלהם קיים, בסדר נכון, ועוצר על הכשל הראשון. אידמפוטנטי —
    אפשר להריץ שוב אחרי תיקון."""
    steps = setup_steps(project)
    header(f"🚀  Setup — {project['name']}: {len(steps)} צעדים")
    for label, _fname, _func in SETUP_SEQUENCE:
        mark = "▶️ " if any(label == s_label for s_label, _ in steps) else "⏭️ "
        print(f"  {mark} {label}")

    for i, (label, func) in enumerate(steps, 1):
        header(f"▶️  צעד {i}/{len(steps)}: {label}")
        if not func(client, project):
            print(f"\n⛔  עצירה — '{label}' לא הושלם. תקן והרץ שוב (setup אידמפוטנטי).")
            return False
    print(f"\n🎉  Setup הושלם — כל {len(steps)} הצעדים עברו.")
    return True


# מיפוי שם-פקודה → פונקציה. הפקודות `all`, `retrieve`, `validate` מטופלות
# בנפרד ב-main() כי החתימה/הזרימה שלהן שונה.
COMMANDS = {
    "objects": cmd_objects,
    "inspect": cmd_inspect,
    "fields": cmd_fields,
    "flows": cmd_flows,
    "home": cmd_home,
    "seed": cmd_seed,
    "layouts": cmd_layouts,
    "actions": cmd_actions,
    "dashboard": cmd_dashboard,
    "debug-fields": cmd_debug_fields,
    "test": cmd_test,
    "setup": cmd_setup,
    "diff": cmd_diff,
}
