"""
CREATE_FIELDS_FINAL.py
----------------------
הפתרון המלא לשדות Lookup ו-Checkbox — מקצה לקצה:

  שלב 1: מלאי אמיתי — שולף דרך Tooling API אילו שדות באמת קיימים.
          (Tooling API מציג את כל השדות, גם כאלה שמוסתרים על ידי FLS —
           בניגוד ל-describe של REST שמסתיר שדות ללא הרשאת שדה!)
  שלב 2: פריסת כל שדות ה-Lookup/Checkbox דרך Metadata Deploy API (ZIP/SOAP)
          — הדרך היחידה שמוכחת כעובדת ב-org הזה. הפריסה אידמפוטנטית:
          שדה קיים פשוט מתעדכן.
  שלב 3: הענקת FLS (FieldPermissions) לכל השדות המותאמים על כל הישויות —
          גם ל-Permission Set "MOTSF_Full" וגם לפרופיל System Administrator.
          *** זה הלקח המרכזי: שדה שנוצר דרך ה-API נוצר ללא FLS לאף פרופיל,
          ולכן הוא לא מופיע ב-describe ולא במסכים — גם לא לאדמין! ***
  שלב 4: אימות סופי — describe דרך REST ובדיקה שכל שדות האפיון נראים.

בטוח להרצה חוזרת (idempotent) בכל השלבים.
"""

import jwt, time, requests, sys, zipfile, io, base64
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

FOLDER = Path(__file__).parent
if not (FOLDER / "Agentic.txt").exists():
    FOLDER = FOLDER.parent
KEY_FILE = FOLDER / "server.key"
CONFIG_FILE = FOLDER / "Agentic.txt"

lines = [l.strip() for l in CONFIG_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
cfg = {}
for i, l in enumerate(lines):
    low = l.lower()
    if low.startswith("base url"):
        cfg["base_url"] = l.split(":", 1)[1].strip().rstrip("/")
    elif "@" in l and "url" not in low:
        cfg["username"] = l
    elif low.startswith("consumer key"):
        cfg["consumer_key"] = lines[i + 1]

private_key = KEY_FILE.read_text()

API_VERSION = "60.0"
PERMISSION_SET_NAME = "MOTSF_Full"
PERMISSION_SET_LABEL = "MOTSF Full Access"
ADMIN_PROFILE_NAME = "System Administrator"


# ---------------------------------------------------------------------------
# עזרים: שמות API
# ---------------------------------------------------------------------------

def to_api(system_name):
    return "".join(p.capitalize() for p in system_name.split("_")) + "__c"

def to_field_api(field_sys):
    return "".join(p.capitalize() for p in field_sys.split("_")) + "__c"

def rel_name(obj_sys, field_sys):
    obj_part = "".join(p.capitalize() for p in obj_sys.split("_"))
    field_part = "".join(p.capitalize() for p in field_sys.split("_"))
    return f"{obj_part}_{field_part}"[:40].rstrip("_")


# ---------------------------------------------------------------------------
# כל הישויות של MOTSF (לשלב ה-FLS)
# ---------------------------------------------------------------------------

MOTSF_OBJECTS = [
    "Importer__c",
    "Request__c", "RequestProduct__c", "RequestProductClassification__c",
    "RequestAgent__c", "RequestApproval__c", "RequestDocument__c",
    "RequestLog__c", "RequestProductLog__c", "RequestDocumentLog__c",
    "License__c", "LicenseProduct__c", "LicenseAgent__c",
    "LicenseProductClassification__c", "LicenseStatusLog__c",
    "LicenseProductStatusLog__c", "User__c",
]


# ---------------------------------------------------------------------------
# שדות Lookup ו-Checkbox מהאפיון
# (obj_sys, field_sys, label, type, related_obj_sys)
# ---------------------------------------------------------------------------

LOOKUP_AND_CHECKBOX_FIELDS = [
    # ---- request ----
    ("request", "license_id",                            "מספר רישיון",                   "Lookup",   "license"),
    ("request", "all_products_approved",                 "כל התוצרים מאושרים",             "Checkbox", None),
    ("request", "all_documents_approved",                "כל המסמכים מאושרים",             "Checkbox", None),
    ("request", "submit_button",                         "כפתור הגשה",                     "Checkbox", None),
    ("request", "check_criminal_record_button",          "כפתור בדיקת רישום פלילי",        "Checkbox", None),
    ("request", "send_for_completion_button",            "כפתור החזרה להשלמה",             "Checkbox", None),
    ("request", "reject_request_button",                 "כפתור דחיית בקשה",               "Checkbox", None),
    ("request", "approve_request_button_import_manager", "כפתור אישור מנהל תחום יבוא",    "Checkbox", None),
    ("request", "approve_request_button_department_manager", "כפתור אישור מנהל אגף",      "Checkbox", None),
    ("request", "generate_pdf_preview_button",           "כפתור הפקת PDF",                 "Checkbox", None),
    ("request", "send_license_button",                   "כפתור שידור רישיון",             "Checkbox", None),

    # ---- request_product ----
    ("request_product", "request_id",                             "מספר בקשה",                  "Lookup",   "request"),
    ("request_product", "request_agent_id",                       "סוכן בבקשה",                 "Lookup",   "request_agent"),
    ("request_product", "all_product_documents_approved",         "כל מסמכי התוצר מאושרים",     "Checkbox", None),
    ("request_product", "is_duplicate_product_classification",    "סיווג כפול",                 "Checkbox", None),
    ("request_product", "is_duplicate_product_under_same_agent",  "תוצר כפול תחת אותו סוכן",   "Checkbox", None),
    ("request_product", "approve_product_button",                 "כפתור אישור תוצר",           "Checkbox", None),
    ("request_product", "send_product_for_completion_button",     "כפתור החזרה להשלמה",         "Checkbox", None),
    ("request_product", "reject_product_button",                  "כפתור דחיית תוצר",           "Checkbox", None),

    # ---- request_product_classification ----
    ("request_product_classification", "request_product_id",        "תוצר בבקשה",          "Lookup",   "request_product"),
    ("request_product_classification", "license_classification_id", "סיווג תוצר ברישיון",  "Lookup",   "license_product_classification"),
    ("request_product_classification", "is_active",                 "פעיל",                 "Checkbox", None),

    # ---- request_agent ----
    ("request_agent", "license_agent_id", "סוכן ברישיון", "Lookup", "license_agent"),

    # ---- request_approval ----
    ("request_approval", "request_id",       "מספר בקשה",    "Lookup", "request"),
    ("request_approval", "approval_user_id", "משתמש מאשר",   "Lookup", "user"),

    # ---- request_document ----
    ("request_document", "request_id", "מספר בקשה",    "Lookup", "request"),
    ("request_document", "license_id", "מספר רישיון",  "Lookup", "license"),

    # ---- request_log ----
    ("request_log", "request_id", "מספר בקשה", "Lookup", "request"),

    # ---- request_product_log ----
    ("request_product_log", "request_product_id", "תוצר בבקשה", "Lookup", "request_product"),

    # ---- request_document_log ----
    ("request_document_log", "document_id", "מסמך", "Lookup", "request_document"),

    # ---- license ----
    ("license", "is_due_for_renewal", "ממתין לחידוש", "Checkbox", None),

    # ---- license_product ----
    ("license_product", "license_id",       "מספר רישיון",    "Lookup", "license"),
    ("license_product", "license_agent_id", "סוכן ברישיון",   "Lookup", "license_agent"),

    # ---- license_product_classification ----
    ("license_product_classification", "product_id", "תוצר ברישיון", "Lookup", "license_product"),

    # ---- license_status_log ----
    ("license_status_log", "license_id",  "מספר רישיון",               "Lookup", "license"),
    ("license_status_log", "request_id",  "מספר בקשה המקושרת לרישיון", "Lookup", "request"),

    # ---- license_product_status_log ----
    ("license_product_status_log", "product_id", "תוצר ברישיון",                "Lookup", "license_product"),
    ("license_product_status_log", "request_id", "מספר בקשה המקושרת לסטטוס",    "Lookup", "request"),
]


# ---------------------------------------------------------------------------
# עזרי REST
# ---------------------------------------------------------------------------

def soql(api, headers, query):
    r = requests.get(f"{api}/query?q={quote(query)}", headers=headers, timeout=30)
    r.raise_for_status()
    return r.json().get("records", [])

def tooling_soql(instance_url, headers, query):
    url = f"{instance_url}/services/data/v{API_VERSION}/tooling/query"
    r = requests.get(url, headers=headers, params={"q": query}, timeout=30)
    r.raise_for_status()
    return r.json().get("records", [])


# ---------------------------------------------------------------------------
# שלב 1: מלאי שדות אמיתי דרך Tooling API (עוקף FLS)
# ---------------------------------------------------------------------------

def get_real_fields(instance_url, headers):
    """מחזיר dict: {Object__c: set(FieldName__c)} — מה שבאמת קיים ב-org."""
    inventory = {}
    for obj in MOTSF_OBJECTS:
        ent = tooling_soql(instance_url, headers,
            f"SELECT DurableId FROM EntityDefinition WHERE QualifiedApiName = '{obj}'")
        if not ent:
            inventory[obj] = None  # הישות לא קיימת בכלל
            continue
        durable_id = ent[0]["DurableId"]
        fields = tooling_soql(instance_url, headers,
            f"SELECT DeveloperName FROM CustomField WHERE TableEnumOrId = '{durable_id}'")
        inventory[obj] = {f["DeveloperName"] + "__c" for f in fields}
    return inventory


# ---------------------------------------------------------------------------
# שלב 2: Deploy ZIP — יצירת השדות
# ---------------------------------------------------------------------------

def field_xml(obj_sys, field_sys, label, ftype, related_obj_sys):
    field_api = to_field_api(field_sys)
    label_escaped = escape(label)
    if ftype == "Lookup":
        ref = to_api(related_obj_sys)
        rn = rel_name(obj_sys, field_sys)
        return (
            f"    <fields>\n"
            f"        <fullName>{field_api}</fullName>\n"
            f"        <label>{label_escaped}</label>\n"
            f"        <type>Lookup</type>\n"
            f"        <referenceTo>{ref}</referenceTo>\n"
            f"        <relationshipLabel>{label_escaped}</relationshipLabel>\n"
            f"        <relationshipName>{rn}</relationshipName>\n"
            f"        <deleteConstraint>SetNull</deleteConstraint>\n"
            f"        <required>false</required>\n"
            f"    </fields>"
        )
    else:  # Checkbox
        return (
            f"    <fields>\n"
            f"        <fullName>{field_api}</fullName>\n"
            f"        <label>{label_escaped}</label>\n"
            f"        <type>Checkbox</type>\n"
            f"        <defaultValue>false</defaultValue>\n"
            f"    </fields>"
        )


def build_zip(fields_to_deploy):
    by_obj = {}
    for (obj_sys, field_sys, label, ftype, related) in fields_to_deploy:
        obj_api = to_api(obj_sys)
        by_obj.setdefault(obj_api, []).append(
            field_xml(obj_sys, field_sys, label, ftype, related)
        )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # CustomField (Obj.Field) ולא CustomObject — רישום CustomObject עם קובץ
        # שמכיל רק שדות נכשל: 'Must specify a non-empty label for the CustomObject'
        field_members = "\n".join(
            f"        <members>{to_api(o)}.{to_field_api(f)}</members>"
            for (o, f, *_rest) in sorted(fields_to_deploy, key=lambda t: (to_api(t[0]), to_field_api(t[1])))
        )
        package_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
    <types>
{field_members}
        <name>CustomField</name>
    </types>
    <version>{API_VERSION}</version>
</Package>"""
        zf.writestr("package.xml", package_xml)

        # קובץ .object עם שדות בלבד — deploy ממזג, לא מוחק שדות קיימים
        for obj_api, fields_xml_list in by_obj.items():
            fields_block = "\n".join(fields_xml_list)
            obj_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">
{fields_block}
</CustomObject>"""
            zf.writestr(f"objects/{obj_api}.object", obj_xml)

    return base64.b64encode(buf.getvalue()).decode()


def deploy(instance_url, access_token, zip_b64):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPAction": '""',
    }
    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader>
      <met:sessionId>{access_token}</met:sessionId>
    </met:SessionHeader>
  </soapenv:Header>
  <soapenv:Body>
    <met:deploy>
      <met:ZipFile>{zip_b64}</met:ZipFile>
      <met:DeployOptions>
        <met:allowMissingFiles>false</met:allowMissingFiles>
        <met:autoUpdatePackage>false</met:autoUpdatePackage>
        <met:checkOnly>false</met:checkOnly>
        <met:ignoreWarnings>true</met:ignoreWarnings>
        <met:performRetrieve>false</met:performRetrieve>
        <met:purgeOnDelete>false</met:purgeOnDelete>
        <met:rollbackOnError>false</met:rollbackOnError>
        <met:singlePackage>true</met:singlePackage>
        <met:testLevel>NoTestRun</met:testLevel>
      </met:DeployOptions>
    </met:deploy>
  </soapenv:Body>
</soapenv:Envelope>"""

    r = requests.post(f"{instance_url}/services/Soap/m/{API_VERSION}",
                      headers=headers, data=soap.encode("utf-8"), timeout=120)
    text = r.text
    for tag in ("<id>", "<asyncProcessId>"):
        if tag in text:
            end_tag = tag.replace("<", "</")
            return text.split(tag)[1].split(end_tag)[0]
    print(f"  ❌ Deploy נכשל:\n{text[:800]}")
    return None


def check_deploy(instance_url, access_token, pid):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPAction": '""',
    }
    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader>
      <met:sessionId>{access_token}</met:sessionId>
    </met:SessionHeader>
  </soapenv:Header>
  <soapenv:Body>
    <met:checkDeployStatus>
      <met:asyncProcessId>{pid}</met:asyncProcessId>
      <met:includeDetails>true</met:includeDetails>
    </met:checkDeployStatus>
  </soapenv:Body>
</soapenv:Envelope>"""

    for attempt in range(45):
        time.sleep(4)
        r = requests.post(f"{instance_url}/services/Soap/m/{API_VERSION}",
                          headers=headers, data=soap.encode("utf-8"), timeout=60)
        text = r.text

        if "<done>true</done>" in text:
            success = "<success>true</success>" in text
            comp_ok = text.count("<componentSuccesses>")
            errors = []
            for part in text.split("<componentFailures>")[1:]:
                msg  = part.split("<problem>")[1].split("</problem>")[0]  if "<problem>"  in part else ""
                name = part.split("<fullName>")[1].split("</fullName>")[0] if "<fullName>" in part else ""
                errors.append(f"{name}: {msg}")
            if success and not errors:
                print(f"  ✅ Deploy הצליח ({comp_ok} רכיבים)")
            else:
                print(f"  {'⚠️' if success else '❌'} Deploy הסתיים: {comp_ok} הצליחו, {len(errors)} נכשלו")
                for e in errors:
                    print(f"     ❌ {e}")
            return success

        state = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
        print(f"  ⏳ [{attempt+1}/45] status={state}")

    print("  ❌ timeout — בדוק ב-Salesforce Setup > Deploy Status")
    return False


# ---------------------------------------------------------------------------
# שלב 3: FLS — FieldPermissions לכל השדות, לכל הפרופילים הרלוונטיים
# ---------------------------------------------------------------------------

def composite_insert(api, headers, records):
    """הכנסה בצבירים של עד 200 רשומות. מחזיר (נוצרו, נכשלו[list])."""
    created, failed = 0, []
    for i in range(0, len(records), 200):
        chunk = records[i:i+200]
        r = requests.post(f"{api}/composite/sobjects", headers=headers,
                          json={"allOrNone": False, "records": chunk}, timeout=60)
        results = r.json() if r.status_code == 200 else []
        if not isinstance(results, list):
            failed.extend([(rec, str(results)) for rec in chunk])
            continue
        for rec, res in zip(chunk, results):
            if res.get("success"):
                created += 1
            else:
                errs = "; ".join(e.get("message", "") for e in res.get("errors", []))
                failed.append((rec, errs))
    return created, failed


def ensure_permission_set(api, headers, username):
    """מוודא ש-MOTSF_Full קיים, משויך למשתמש, ועם ObjectPermissions עדכניים."""
    ps = soql(api, headers, f"SELECT Id FROM PermissionSet WHERE Name = '{PERMISSION_SET_NAME}'")
    if ps:
        ps_id = ps[0]["Id"]
        print(f"  ℹ️  Permission Set קיים ({ps_id})")
    else:
        r = requests.post(f"{api}/sobjects/PermissionSet", headers=headers,
                          json={"Name": PERMISSION_SET_NAME, "Label": PERMISSION_SET_LABEL}, timeout=30)
        if r.status_code not in (200, 201):
            print(f"  ❌ יצירת PermissionSet נכשלה: {r.text[:300]}")
            return None
        ps_id = r.json()["id"]
        print(f"  ✅ Permission Set נוצר ({ps_id})")

    # ObjectPermissions לכל הישויות (בשמות העדכניים!)
    existing = {rec["SobjectType"] for rec in soql(api, headers,
        f"SELECT SobjectType FROM ObjectPermissions WHERE ParentId = '{ps_id}'")}
    to_add = [{
        "attributes": {"type": "ObjectPermissions"},
        "ParentId": ps_id, "SobjectType": obj,
        "PermissionsRead": True, "PermissionsCreate": True,
        "PermissionsEdit": True, "PermissionsDelete": True,
        "PermissionsViewAllRecords": True, "PermissionsModifyAllRecords": True,
    } for obj in MOTSF_OBJECTS if obj not in existing]
    if to_add:
        created, failed = composite_insert(api, headers, to_add)
        print(f"  🛡️  ObjectPermissions: ✅ {created} נוספו, ❌ {len(failed)} נכשלו")
        for rec, err in failed:
            print(f"     ❌ {rec['SobjectType']}: {err}")
    else:
        print(f"  🛡️  ObjectPermissions: הכל קיים")

    # שיוך למשתמש
    users = soql(api, headers, f"SELECT Id FROM User WHERE Username = '{username}'")
    if users:
        user_id = users[0]["Id"]
        assigned = soql(api, headers,
            f"SELECT Id FROM PermissionSetAssignment WHERE PermissionSetId = '{ps_id}' AND AssigneeId = '{user_id}'")
        if not assigned:
            r = requests.post(f"{api}/sobjects/PermissionSetAssignment", headers=headers,
                              json={"PermissionSetId": ps_id, "AssigneeId": user_id}, timeout=30)
            print(f"  👤 שיוך למשתמש: {'✅' if r.status_code in (200, 201) else '❌ ' + r.text[:200]}")
        else:
            print(f"  👤 שיוך למשתמש: כבר קיים")
    return ps_id


def grant_fls(api, headers, parent_id, parent_label, inventory):
    """מעניק Read+Edit על כל השדות המותאמים של כל ישויות MOTSF."""
    existing = {rec["Field"] for rec in soql(api, headers,
        f"SELECT Field FROM FieldPermissions WHERE ParentId = '{parent_id}'")}

    records = []
    for obj, fields in inventory.items():
        if not fields:
            continue
        for fld in sorted(fields):
            full = f"{obj}.{fld}"
            if full in existing:
                continue
            records.append({
                "attributes": {"type": "FieldPermissions"},
                "ParentId": parent_id, "SobjectType": obj, "Field": full,
                "PermissionsRead": True, "PermissionsEdit": True,
            })

    if not records:
        print(f"  ✅ {parent_label}: כל ההרשאות כבר קיימות")
        return

    created, failed = composite_insert(api, headers, records)
    print(f"  📝 {parent_label}: ✅ {created} הרשאות שדה נוספו, ❌ {len(failed)} נכשלו")
    # שדות חובה / Master-Detail אינם ניתנים להגדרת FLS — שגיאה צפויה ולא מזיקה
    for rec, err in failed:
        print(f"     ⚠️  {rec['Field']}: {err}")


# ---------------------------------------------------------------------------
# שלב 4: אימות — describe דרך REST (מה שהמשתמש באמת רואה)
# ---------------------------------------------------------------------------

def verify(api, headers):
    print(f"\n  {'ישות':<35} {'באפיון':>7} {'נראה':>6}")
    print(f"  {'-'*35} {'-'*7} {'-'*6}")
    all_ok = True
    spec_by_obj = {}
    for (obj_sys, field_sys, *_rest) in LOOKUP_AND_CHECKBOX_FIELDS:
        spec_by_obj.setdefault(to_api(obj_sys), set()).add(to_field_api(field_sys))

    for obj, spec_fields in sorted(spec_by_obj.items()):
        r = requests.get(f"{api}/sobjects/{obj}/describe", headers=headers, timeout=30)
        if r.status_code != 200:
            print(f"  {obj:<35} {'?':>7} ❌ describe נכשל ({r.status_code})")
            all_ok = False
            continue
        visible = {f["name"] for f in r.json().get("fields", [])}
        found = spec_fields & visible
        missing = spec_fields - visible
        mark = "✅" if not missing else "❌"
        print(f"  {obj:<35} {len(spec_fields):>7} {len(found):>6} {mark}")
        for m in sorted(missing):
            print(f"      ❌ חסר: {m}")
            all_ok = False
    return all_ok


# ---------------------------------------------------------------------------
# הפעלה ראשית
# ---------------------------------------------------------------------------

def run(instance_url, access_token):
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    api = f"{instance_url}/services/data/v{API_VERSION}"

    # ---- שלב 1: מלאי אמיתי ----
    print("\n" + "="*60)
    print("🔎  שלב 1: מלאי שדות אמיתי (Tooling API — עוקף FLS)")
    print("="*60)
    inventory = get_real_fields(instance_url, headers)
    missing_objects = [o for o, f in inventory.items() if f is None]
    for obj in missing_objects:
        print(f"  ⚠️  הישות {obj} לא קיימת ב-org — הרץ קודם CREATE_ENTITY.py")
    spec_missing = []
    spec_existing = 0
    for tup in LOOKUP_AND_CHECKBOX_FIELDS:
        obj_api, field_api = to_api(tup[0]), to_field_api(tup[1])
        existing_fields = inventory.get(obj_api)
        if existing_fields is not None and field_api in existing_fields:
            spec_existing += 1
        else:
            spec_missing.append(tup)
    print(f"  📊 שדות מהאפיון: {spec_existing} כבר קיימים, {len(spec_missing)} חסרים")

    # ---- שלב 2: Deploy ----
    deployable = [t for t in spec_missing if to_api(t[0]) not in missing_objects]
    if deployable:
        print("\n" + "="*60)
        print(f"🚀  שלב 2: Deploy {len(deployable)} שדות (Metadata ZIP)")
        print("="*60)
        zip_b64 = build_zip(deployable)
        pid = deploy(instance_url, access_token, zip_b64)
        if not pid:
            sys.exit(1)
        print(f"  asyncProcessId: {pid}")
        check_deploy(instance_url, access_token, pid)
        # רענון המלאי אחרי הפריסה
        inventory = get_real_fields(instance_url, headers)
    else:
        print("\n🚀  שלב 2: אין שדות חסרים לפריסה — מדלג")

    # ---- שלב 3: FLS ----
    print("\n" + "="*60)
    print("🔓  שלב 3: FLS — הענקת הרשאות שדה (הלב של הפתרון!)")
    print("="*60)
    ps_id = ensure_permission_set(api, headers, cfg["username"])
    if ps_id:
        grant_fls(api, headers, ps_id, f"Permission Set {PERMISSION_SET_NAME}", inventory)

    admin_ps = soql(api, headers,
        f"SELECT Id FROM PermissionSet WHERE IsOwnedByProfile = true AND Profile.Name = '{ADMIN_PROFILE_NAME}'")
    if admin_ps:
        grant_fls(api, headers, admin_ps[0]["Id"], f"פרופיל {ADMIN_PROFILE_NAME}", inventory)
    else:
        print(f"  ⚠️  לא נמצא Permission Set של הפרופיל {ADMIN_PROFILE_NAME}")

    # ---- שלב 4: אימות ----
    print("\n" + "="*60)
    print("🧪  שלב 4: אימות סופי (REST describe)")
    print("="*60)
    ok = verify(api, headers)

    print("\n" + "="*60)
    if ok:
        print("🎉  הכל תקין! כל שדות ה-Lookup וה-Checkbox קיימים ונראים.")
        print("    הצעד הבא: CREATE_FLOWS_VALIDATION.py")
    else:
        print("⚠️  יש שדות חסרים — ראה פירוט למעלה.")
    print("="*60)


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    payload = {
        "iss": cfg["consumer_key"], "sub": cfg["username"],
        "aud": aud, "exp": int(time.time()) + 300,
    }
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    resp = requests.post(
        f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30,
    )
    data = resp.json()
    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)
    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
