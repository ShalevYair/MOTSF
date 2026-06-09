"""
CREATE_FIELDS_DEPLOY.py
-----------------------
יוצר שדות Lookup ו-Checkbox דרך Metadata Deploy API (ZIP/SOAP).
mdapi.CustomField.create() לא עובד לסוגי שדות אלו — זו הדרך הנכונה.

package.xml משתמש ב-CustomObject (לא CustomField) כדי שיתאים
לקבצי .object שב-ZIP.
"""

import jwt, time, requests, sys, zipfile, io, base64
from pathlib import Path
from xml.sax.saxutils import escape

FOLDER = Path(__file__).parent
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
    return f"{obj_part}_{field_part}"[:40]


# ---------------------------------------------------------------------------
# שדות Lookup ו-Checkbox בלבד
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
    ("request_approval", "request_id",      "מספר בקשה",    "Lookup", "request"),
    ("request_approval", "approval_user_id", "משתמש מאשר", "Lookup", "user"),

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
    ("license_product_status_log", "product_id", "תוצר ברישיון",                          "Lookup", "license_product"),
    ("license_product_status_log", "request_id", "מספר בקשה המקושרת לסטטוס",              "Lookup", "request"),
]


# ---------------------------------------------------------------------------
# בניית XML לשדה (fullName = שם השדה בלבד, בלי שם האובייקט)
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


# ---------------------------------------------------------------------------
# בניית ZIP
# package.xml משתמש ב-CustomObject (לא CustomField)
# והשדות נמצאים בתוך קבצי .object
# ---------------------------------------------------------------------------

def build_zip():
    by_obj = {}
    for (obj_sys, field_sys, label, ftype, related) in LOOKUP_AND_CHECKBOX_FIELDS:
        obj_api = to_api(obj_sys)
        by_obj.setdefault(obj_api, []).append(
            field_xml(obj_sys, field_sys, label, ftype, related)
        )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:

        # package.xml — CustomObject עם שמות האובייקטים
        obj_members = "\n".join(
            f"        <members>{obj_api}</members>" for obj_api in by_obj
        )
        package_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
    <types>
{obj_members}
        <name>CustomObject</name>
    </types>
    <version>60.0</version>
</Package>"""
        zf.writestr("package.xml", package_xml)

        # קובץ .object לכל אובייקט — רק השדות, בלי מטא-נתונים של האובייקט (לא ימחק שדות קיימים)
        for obj_api, fields_xml_list in by_obj.items():
            fields_block = "\n".join(fields_xml_list)
            obj_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">
{fields_block}
</CustomObject>"""
            zf.writestr(f"objects/{obj_api}.object", obj_xml)

    return base64.b64encode(buf.getvalue()).decode()


# ---------------------------------------------------------------------------
# Deploy + StatusCheck
# ---------------------------------------------------------------------------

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
    <met:CallOptions/>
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

    r = requests.post(f"{instance_url}/services/Soap/m/60.0",
                      headers=headers, data=soap.encode("utf-8"), timeout=60)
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

    for attempt in range(30):
        time.sleep(4)
        r = requests.post(f"{instance_url}/services/Soap/m/60.0",
                          headers=headers, data=soap.encode("utf-8"), timeout=60)
        text = r.text

        if "<done>true</done>" in text:
            success = "<success>true</success>" in text
            if success:
                # בדוק גם אם יש componentSuccesses
                comp_ok = text.count("<componentSuccesses>") 
                print(f"  ✅ Deploy הצליח ({comp_ok} רכיבים עובדו בהצלחה)")
            else:
                errors = []
                for part in text.split("<componentFailures>")[1:]:
                    msg  = part.split("<problem>")[1].split("</problem>")[0]  if "<problem>"  in part else ""
                    name = part.split("<fullName>")[1].split("</fullName>")[0] if "<fullName>" in part else ""
                    errors.append(f"{name}: {msg}")
                print(f"  ❌ Deploy נכשל ({len(errors)} שגיאות):")
                for e in errors[:20]:
                    print(f"     {e}")
            return success

        state = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
        print(f"  ⏳ [{attempt+1}/30] status={state}")

    print("  ❌ timeout — בדוק ב-Salesforce Setup > Deploy Status")
    return False


# ---------------------------------------------------------------------------
# הפעלה ראשית
# ---------------------------------------------------------------------------

def run(instance_url, access_token):
    total = len(LOOKUP_AND_CHECKBOX_FIELDS)
    lookups   = sum(1 for *_, t, _ in LOOKUP_AND_CHECKBOX_FIELDS if t == "Lookup")
    checkboxes = total - lookups
    print(f"\n📋  {total} שדות לפריסה: {lookups} Lookup, {checkboxes} Checkbox")

    print("\n" + "="*60)
    print("📦  בניית חבילת Metadata")
    print("="*60)
    zip_b64 = build_zip()
    print(f"  ✅ ZIP נבנה ({len(zip_b64)//1024} KB)")

    print("\n" + "="*60)
    print("🚀  Deploy ל-Salesforce")
    print("="*60)
    pid = deploy(instance_url, access_token, zip_b64)
    if not pid:
        return
    print(f"  asyncProcessId: {pid}")
    print("  ממתין לסיום...")
    check_deploy(instance_url, access_token, pid)


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    payload = {
        "iss": cfg["consumer_key"],
        "sub": cfg["username"],
        "aud": aud,
        "exp": int(time.time()) + 300,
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
