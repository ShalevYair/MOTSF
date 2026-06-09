"""
CREATE_FIELDS_TOOLING.py
------------------------
יוצר שדות Lookup ו-Checkbox דרך Salesforce Tooling API (REST).
יוצר שדה אחד-אחד, עם הודעת שגיאה מפורטת לכל שדה.
"""

import jwt, time, requests, sys, json
from pathlib import Path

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
# עזרים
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
# שדות Lookup ו-Checkbox
# (obj_sys, field_sys, label, type, related_obj_sys)
# ---------------------------------------------------------------------------

FIELDS = [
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
# יצירת שדה בודד דרך Tooling API
# ---------------------------------------------------------------------------

def create_field(instance_url, access_token, obj_sys, field_sys, label, ftype, related_obj_sys):
    obj_api   = to_api(obj_sys)
    field_api = to_field_api(field_sys)
    full_name = f"{obj_api}.{field_api}"

    if ftype == "Lookup":
        metadata = {
            "label": label,
            "type": "Lookup",
            "referenceTo": to_api(related_obj_sys),
            "relationshipName": rel_name(obj_sys, field_sys),
            "deleteConstraint": "SetNull",
        }
    else:  # Checkbox
        metadata = {
            "label": label,
            "type": "Checkbox",
            "defaultValue": False,
        }

    body = {"FullName": full_name, "Metadata": metadata}
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    url = f"{instance_url}/services/data/v60.0/tooling/sobjects/CustomField"
    r = requests.post(url, headers=headers, json=body, timeout=30)

    if r.status_code in (200, 201):
        return True, None
    else:
        err = r.text[:300]
        # בדיקה אם השדה כבר קיים
        if "duplicate" in err.lower() or "already exists" in err.lower():
            return True, "already exists"
        return False, err


# ---------------------------------------------------------------------------
# הפעלה ראשית
# ---------------------------------------------------------------------------

def run(instance_url, access_token):
    total = len(FIELDS)
    lookups   = sum(1 for *_, t, _ in FIELDS if t == "Lookup")
    checkboxes = total - lookups
    print(f"\n📋  {total} שדות ליצירה: {lookups} Lookup, {checkboxes} Checkbox")
    print()

    success_count = 0
    skipped_count = 0
    failures = []

    for (obj_sys, field_sys, label, ftype, related) in FIELDS:
        obj_api   = to_api(obj_sys)
        field_api = to_field_api(field_sys)
        full_name = f"{obj_api}.{field_api}"

        ok, err = create_field(instance_url, access_token, obj_sys, field_sys, label, ftype, related)
        if ok:
            if err == "already exists":
                skipped_count += 1
                print(f"  ⏭️  {full_name}")
            else:
                success_count += 1
                print(f"  ✅  {full_name}")
        else:
            failures.append((full_name, err))
            print(f"  ❌  {full_name}: {err}")

        time.sleep(0.3)  # למנוע rate limit

    print(f"\n📊 סיכום: ✅ נוצרו {success_count}  |  ⏭️ קיימים {skipped_count}  |  ❌ נכשלו {len(failures)}")
    if failures:
        print("\nשדות שנכשלו:")
        for name, err in failures:
            print(f"  ❌ {name}")
            print(f"     {err}")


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
