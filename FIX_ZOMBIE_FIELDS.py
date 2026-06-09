"""
FIX_ZOMBIE_FIELDS.py
--------------------
שלב 1: מוחק zombie fields דרך destructiveChanges.xml (Metadata SOAP Deploy)
שלב 2: פורוס מחדש את כל השדות שנמחקו (SOAP Deploy רגיל)

TEST_MODE = True  → בודק רק על AllProductsApproved__c ב-Request__c
TEST_MODE = False → מוחק ופורוס מחדש את כל ה-zombies בכל הישויות

Zombie = שדה שקיים ב-Tooling API אבל לא ב-REST describe
"""

import jwt, time, requests, sys, zipfile, io, base64
from pathlib import Path
from xml.sax.saxutils import escape

# ============================================================
# הגדרות
# ============================================================

TEST_MODE = True   # <-- שנה ל-False להרצה מלאה

FOLDER = Path(__file__).parent
if not (FOLDER / "Agentic.txt").exists():
    FOLDER = FOLDER.parent

KEY_FILE    = FOLDER / "server.key"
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


# ============================================================
# רשימת כל ה-Zombie fields
# (obj_api, field_developer_name_without__c)
# אלה שדות שקיימים ב-Tooling API אבל לא ב-describe
# ============================================================

# Request__c — 24 zombies (אומתו ב-DEBUG_FIELD.py)
REQUEST_ZOMBIES = [
    ("Request__c",  "AllDocumentsApproved"),
    ("Request__c",  "AllProductsApproved"),
    ("Request__c",  "ApproveRequestButtonDepartmentManager"),
    ("Request__c",  "ApproveRequestButtonImportManager"),
    ("Request__c",  "CheckCriminalRecordButton"),
    ("Request__c",  "CompanyAddress"),
    ("Request__c",  "CriminalRecordStatus"),
    ("Request__c",  "DocumentsCount"),
    ("Request__c",  "GeneralRemark"),
    ("Request__c",  "GeneratePdfPreviewButton"),
    ("Request__c",  "InternalRemark"),
    ("Request__c",  "LicenseDocumentPath"),
    ("Request__c",  "LicenseId"),
    ("Request__c",  "NewExpirationDate"),
    ("Request__c",  "PaymentStatus"),
    ("Request__c",  "PermitId"),           # שדה ישן מגרסה קודמת — מחיקה בלי יצירה מחדש
    ("Request__c",  "ProductsCount"),
    ("Request__c",  "RejectRequestButton"),
    ("Request__c",  "RequestStatusDate"),
    ("Request__c",  "RequiredDocumentsAttachedCount"),
    ("Request__c",  "RequiredDocumentsTotalCount"),
    ("Request__c",  "SendForCompletionButton"),
    ("Request__c",  "SendLicenseButton"),
    ("Request__c",  "SubmitButton"),
]

# שאר הישויות — כל שדות Lookup ו-Checkbox (נוצרו באותו גל בעייתי)
OTHER_ZOMBIES = [
    # request_product
    ("RequestProduct__c",               "RequestId"),
    ("RequestProduct__c",               "RequestAgentId"),
    ("RequestProduct__c",               "AllProductDocumentsApproved"),
    ("RequestProduct__c",               "IsDuplicateProductClassification"),
    ("RequestProduct__c",               "IsDuplicateProductUnderSameAgent"),
    ("RequestProduct__c",               "ApproveProductButton"),
    ("RequestProduct__c",               "SendProductForCompletionButton"),
    ("RequestProduct__c",               "RejectProductButton"),
    # request_product_classification
    ("RequestProductClassification__c", "RequestProductId"),
    ("RequestProductClassification__c", "LicenseClassificationId"),
    ("RequestProductClassification__c", "IsActive"),
    # request_agent
    ("RequestAgent__c",                 "LicenseAgentId"),
    # request_approval
    ("RequestApproval__c",              "RequestId"),
    ("RequestApproval__c",              "ApprovalUserId"),
    # request_document
    ("RequestDocument__c",              "RequestId"),
    ("RequestDocument__c",              "LicenseId"),
    # request_log
    ("RequestLog__c",                   "RequestId"),
    # request_product_log
    ("RequestProductLog__c",            "RequestProductId"),
    # request_document_log
    ("RequestDocumentLog__c",           "DocumentId"),
    # license
    ("License__c",                      "IsDueForRenewal"),
    # license_product
    ("LicenseProduct__c",               "LicenseId"),
    ("LicenseProduct__c",               "LicenseAgentId"),
    # license_product_classification
    ("LicenseProductClassification__c", "ProductId"),
    # license_status_log
    ("LicenseStatusLog__c",             "LicenseId"),
    ("LicenseStatusLog__c",             "RequestId"),
    # license_product_status_log
    ("LicenseProductStatusLog__c",      "ProductId"),
    ("LicenseProductStatusLog__c",      "RequestId"),
]


# ============================================================
# שדות להפצה מחדש (אחרי המחיקה)
# כולל: Lookup/Checkbox מכל הישויות + שדות non-Lookup/Checkbox
#        שהיו zombies על Request__c
# ============================================================

def to_api(system_name):
    return "".join(p.capitalize() for p in system_name.split("_")) + "__c"

def rel_name(obj_sys, field_sys):
    return ("_".join(p.capitalize() for p in obj_sys.split("_")) +
            "_" +
            "_".join(p.capitalize() for p in field_sys.split("_")))[:40]


REDEPLOY_FIELDS_LOOKUP_CHECKBOX = [
    # ---- request ----
    ("request", "license_id",                                "מספר רישיון",                       "Lookup",   "license"),
    ("request", "all_products_approved",                     "כל התוצרים מאושרים",                "Checkbox", None),
    ("request", "all_documents_approved",                    "כל המסמכים מאושרים",                "Checkbox", None),
    ("request", "submit_button",                             "כפתור הגשה",                        "Checkbox", None),
    ("request", "check_criminal_record_button",              "כפתור בדיקת רישום פלילי",           "Checkbox", None),
    ("request", "send_for_completion_button",                "כפתור החזרה להשלמה",                "Checkbox", None),
    ("request", "reject_request_button",                     "כפתור דחיית בקשה",                  "Checkbox", None),
    ("request", "approve_request_button_import_manager",     "כפתור אישור מנהל תחום יבוא",       "Checkbox", None),
    ("request", "approve_request_button_department_manager", "כפתור אישור מנהל אגף",             "Checkbox", None),
    ("request", "generate_pdf_preview_button",               "כפתור הפקת PDF",                    "Checkbox", None),
    ("request", "send_license_button",                       "כפתור שידור רישיון",                "Checkbox", None),
    # ---- request_product ----
    ("request_product", "request_id",                             "מספר בקשה",                   "Lookup",   "request"),
    ("request_product", "request_agent_id",                       "סוכן בבקשה",                  "Lookup",   "request_agent"),
    ("request_product", "all_product_documents_approved",         "כל מסמכי התוצר מאושרים",      "Checkbox", None),
    ("request_product", "is_duplicate_product_classification",    "סיווג כפול",                  "Checkbox", None),
    ("request_product", "is_duplicate_product_under_same_agent",  "תוצר כפול תחת אותו סוכן",    "Checkbox", None),
    ("request_product", "approve_product_button",                 "כפתור אישור תוצר",            "Checkbox", None),
    ("request_product", "send_product_for_completion_button",     "כפתור החזרה להשלמה",          "Checkbox", None),
    ("request_product", "reject_product_button",                  "כפתור דחיית תוצר",            "Checkbox", None),
    # ---- request_product_classification ----
    ("request_product_classification", "request_product_id",        "תוצר בבקשה",               "Lookup",   "request_product"),
    ("request_product_classification", "license_classification_id", "סיווג תוצר ברישיון",        "Lookup",   "license_product_classification"),
    ("request_product_classification", "is_active",                 "פעיל",                      "Checkbox", None),
    # ---- request_agent ----
    ("request_agent", "license_agent_id", "סוכן ברישיון", "Lookup", "license_agent"),
    # ---- request_approval ----
    ("request_approval", "request_id",       "מספר בקשה",   "Lookup", "request"),
    ("request_approval", "approval_user_id", "משתמש מאשר",  "Lookup", "user"),
    # ---- request_document ----
    ("request_document", "request_id", "מספר בקשה",   "Lookup", "request"),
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
    ("license_product", "license_id",       "מספר רישיון",   "Lookup", "license"),
    ("license_product", "license_agent_id", "סוכן ברישיון",  "Lookup", "license_agent"),
    # ---- license_product_classification ----
    ("license_product_classification", "product_id", "תוצר ברישיון", "Lookup", "license_product"),
    # ---- license_status_log ----
    ("license_status_log", "license_id", "מספר רישיון",               "Lookup", "license"),
    ("license_status_log", "request_id", "מספר בקשה המקושרת לרישיון", "Lookup", "request"),
    # ---- license_product_status_log ----
    ("license_product_status_log", "product_id", "תוצר ברישיון",             "Lookup", "license_product"),
    ("license_product_status_log", "request_id", "מספר בקשה המקושרת לסטטוס", "Lookup", "request"),
]

# שדות Request__c שהיו zombies מסוג NON-Lookup/Non-Checkbox
REQUEST_EXTRA_REDEPLOY = [
    # (field_developer_name, label, xml_body)
    ("CompanyAddress__c",              "כתובת",
     "<type>Text</type><length>255</length><required>false</required>"),
    ("InternalRemark__c",              "הערה פנימית",
     "<type>LongTextArea</type><length>32768</length><visibleLines>5</visibleLines>"),
    ("GeneralRemark__c",               "הערה כללית",
     "<type>LongTextArea</type><length>32768</length><visibleLines>5</visibleLines>"),
    ("ProductsCount__c",               "מספר תוצרים",
     "<type>Number</type><precision>18</precision><scale>0</scale><required>false</required>"),
    ("DocumentsCount__c",              "מספר מסמכים",
     "<type>Number</type><precision>18</precision><scale>0</scale><required>false</required>"),
    ("RequestStatusDate__c",           "תאריך עדכון סטטוס אחרון",
     "<type>DateTime</type><required>false</required>"),
    ("RequiredDocumentsAttachedCount__c","מספר מסמכי חובה מצורפים",
     "<type>Number</type><precision>18</precision><scale>0</scale><required>false</required>"),
    ("RequiredDocumentsTotalCount__c", "סה\"כ מסמכי חובה נדרשים",
     "<type>Number</type><precision>18</precision><scale>0</scale><required>false</required>"),
    ("CriminalRecordStatus__c",        "סטטוס רישום פלילי",
     """<type>Picklist</type>
        <valueSet>
            <valueSetDefinition>
                <sorted>false</sorted>
                <value><fullName>לא נבדק</fullName><label>לא נבדק</label><default>false</default></value>
                <value><fullName>נקי</fullName><label>נקי</label><default>false</default></value>
                <value><fullName>קיים רישום</fullName><label>קיים רישום</label><default>false</default></value>
            </valueSetDefinition>
        </valueSet>"""),
    ("PaymentStatus__c",               "סטטוס תשלום אגרה",
     """<type>Picklist</type>
        <valueSet>
            <valueSetDefinition>
                <sorted>false</sorted>
                <value><fullName>ממתין</fullName><label>ממתין</label><default>false</default></value>
                <value><fullName>confirmed</fullName><label>confirmed</label><default>false</default></value>
                <value><fullName>נכשל</fullName><label>נכשל</label><default>false</default></value>
            </valueSetDefinition>
        </valueSet>"""),
    ("LicenseDocumentPath__c",         "מיקום מסמך הרישיון",
     "<type>Text</type><length>500</length><required>false</required>"),
    ("NewExpirationDate__c",           "תאריך תוקף חדש לחידוש",
     "<type>Date</type><required>false</required>"),
]


# ============================================================
# בניית XML לשדה
# ============================================================

def field_xml_lookup_checkbox(obj_sys, field_sys, label, ftype, related_obj_sys):
    field_api = to_api(field_sys.replace("__c", "") if field_sys.endswith("__c") else field_sys)
    # remove __c suffix for the fullName inside the object file (fullName = field name only)
    field_api_name = "".join(p.capitalize() for p in field_sys.split("_")) + "__c"
    label_e = escape(label)
    if ftype == "Lookup":
        ref = to_api(related_obj_sys)
        rn  = rel_name(obj_sys, field_sys)
        return (
            f"    <fields>\n"
            f"        <fullName>{field_api_name}</fullName>\n"
            f"        <label>{label_e}</label>\n"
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
            f"        <fullName>{field_api_name}</fullName>\n"
            f"        <label>{label_e}</label>\n"
            f"        <type>Checkbox</type>\n"
            f"        <defaultValue>false</defaultValue>\n"
            f"    </fields>"
        )


# ============================================================
# SOAP Deploy helper
# ============================================================

def soap_deploy(instance_url, access_token, zip_b64):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPAction": '""',
    }
    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader><met:sessionId>{access_token}</met:sessionId></met:SessionHeader>
  </soapenv:Header>
  <soapenv:Body>
    <met:deploy>
      <met:ZipFile>{zip_b64}</met:ZipFile>
      <met:DeployOptions>
        <met:allowMissingFiles>true</met:allowMissingFiles>
        <met:autoUpdatePackage>false</met:autoUpdatePackage>
        <met:checkOnly>false</met:checkOnly>
        <met:ignoreWarnings>true</met:ignoreWarnings>
        <met:rollbackOnError>false</met:rollbackOnError>
        <met:singlePackage>true</met:singlePackage>
        <met:testLevel>NoTestRun</met:testLevel>
        <met:purgeOnDelete>true</met:purgeOnDelete>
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


def wait_deploy(instance_url, access_token, pid, label="Deploy"):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPAction": '""',
    }
    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader><met:sessionId>{access_token}</met:sessionId></met:SessionHeader>
  </soapenv:Header>
  <soapenv:Body>
    <met:checkDeployStatus>
      <met:asyncProcessId>{pid}</met:asyncProcessId>
      <met:includeDetails>true</met:includeDetails>
    </met:checkDeployStatus>
  </soapenv:Body>
</soapenv:Envelope>"""
    for attempt in range(40):
        time.sleep(5)
        r = requests.post(f"{instance_url}/services/Soap/m/60.0",
                          headers=headers, data=soap.encode("utf-8"), timeout=60)
        text = r.text
        if "<done>true</done>" in text:
            if "<success>true</success>" in text:
                ok   = text.count("<componentSuccesses>")
                fail = text.count("<componentFailures>")
                print(f"  ✅ {label} הצליח — {ok} הצלחות, {fail} כשלונות")
                if fail:
                    for part in text.split("<componentFailures>")[1:21]:
                        name = part.split("<fullName>")[1].split("</fullName>")[0] if "<fullName>" in part else "?"
                        msg  = part.split("<problem>")[1].split("</problem>")[0]   if "<problem>"  in part else "?"
                        print(f"     ❌ {name}: {msg}")
                return True
            else:
                errors = []
                for part in text.split("<componentFailures>")[1:]:
                    msg  = part.split("<problem>")[1].split("</problem>")[0]  if "<problem>"  in part else ""
                    name = part.split("<fullName>")[1].split("</fullName>")[0] if "<fullName>" in part else ""
                    errors.append(f"{name}: {msg}")
                print(f"  ❌ {label} נכשל ({len(errors)} שגיאות):")
                for e in errors[:20]:
                    print(f"     {e}")
                return False
        state = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
        print(f"  ⏳ [{attempt+1}/40] {label} status={state}")
    print("  ❌ timeout")
    return False


# ============================================================
# שלב 1: מחיקת Zombies
# ============================================================

def build_destructive_zip(zombie_list):
    """בונה ZIP עם destructiveChanges.xml ו-package.xml ריק."""
    # קיבוץ לפי אובייקט
    by_obj = {}
    for obj_api, dev_name in zombie_list:
        by_obj.setdefault(obj_api, []).append(dev_name)

    members = []
    for obj_api, dev_names in by_obj.items():
        for dev_name in dev_names:
            members.append(f"        <members>{obj_api}.{dev_name}__c</members>")

    destructive_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
    <types>
{chr(10).join(members)}
        <name>CustomField</name>
    </types>
    <version>60.0</version>
</Package>"""

    empty_package = """<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
    <version>60.0</version>
</Package>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("destructiveChanges.xml", destructive_xml)
        zf.writestr("package.xml", empty_package)
    return base64.b64encode(buf.getvalue()).decode()


# ============================================================
# שלב 2: פריסה מחדש
# ============================================================

def build_redeploy_zip(field_list_lc, request_extras):
    """בונה ZIP לפריסה מחדש של כל השדות שנמחקו."""
    by_obj = {}

    # Lookup + Checkbox
    for (obj_sys, field_sys, label, ftype, related) in field_list_lc:
        obj_api = to_api(obj_sys)
        fxml = field_xml_lookup_checkbox(obj_sys, field_sys, label, ftype, related)
        by_obj.setdefault(obj_api, []).append(fxml)

    # שדות Request__c נוספים (Text/Number/Picklist/Date וכו')
    for (field_api_name, label, inner_xml) in request_extras:
        label_e = escape(label)
        fxml = (
            f"    <fields>\n"
            f"        <fullName>{field_api_name}</fullName>\n"
            f"        <label>{label_e}</label>\n"
            f"        {inner_xml.strip()}\n"
            f"    </fields>"
        )
        by_obj.setdefault("Request__c", []).append(fxml)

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

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("package.xml", package_xml)
        for obj_api, fields_list in by_obj.items():
            fields_block = "\n".join(fields_list)
            obj_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">
{fields_block}
</CustomObject>"""
            zf.writestr(f"objects/{obj_api}.object", obj_xml)
    return base64.b64encode(buf.getvalue()).decode()


# ============================================================
# הפעלה ראשית
# ============================================================

def run(instance_url, access_token):
    if TEST_MODE:
        print("\n🔬  TEST_MODE=True — בודק רק על AllProductsApproved__c")
        zombie_list    = [("Request__c", "AllProductsApproved")]
        redeploy_lc    = [("request", "all_products_approved", "כל התוצרים מאושרים", "Checkbox", None)]
        redeploy_extra = []
    else:
        print("\n🚀  TEST_MODE=False — מוחק ופורוס מחדש את כל ה-zombies")
        zombie_list    = REQUEST_ZOMBIES + OTHER_ZOMBIES
        redeploy_lc    = REDEPLOY_FIELDS_LOOKUP_CHECKBOX
        redeploy_extra = REQUEST_EXTRA_REDEPLOY

    # ----- שלב 1: מחיקה -----
    print("\n" + "="*60)
    print(f"🗑️   שלב 1: מחיקת {len(zombie_list)} zombie fields")
    print("="*60)
    del_zip = build_destructive_zip(zombie_list)
    print(f"  ZIP נבנה ({len(del_zip)//1024} KB)")
    pid = soap_deploy(instance_url, access_token, del_zip)
    if not pid:
        print("  ❌ deploy נכשל — עוצר.")
        return
    print(f"  asyncProcessId: {pid}")
    ok = wait_deploy(instance_url, access_token, pid, "מחיקה")
    if not ok:
        print("  ⚠️  המחיקה נכשלה חלקית — ממשיך לפריסה מחדש בכל זאת")

    # המתנה קצרה לאחר מחיקה
    print("\n⏳  ממתין 10 שניות לפני פריסה מחדש...")
    time.sleep(10)

    # ----- שלב 2: פריסה מחדש -----
    total_lc    = len(redeploy_lc)
    total_extra = len(redeploy_extra)
    print("\n" + "="*60)
    print(f"📦  שלב 2: פריסה מחדש של {total_lc + total_extra} שדות")
    print("="*60)
    re_zip = build_redeploy_zip(redeploy_lc, redeploy_extra)
    print(f"  ZIP נבנה ({len(re_zip)//1024} KB)")
    pid2 = soap_deploy(instance_url, access_token, re_zip)
    if not pid2:
        print("  ❌ deploy נכשל.")
        return
    print(f"  asyncProcessId: {pid2}")
    wait_deploy(instance_url, access_token, pid2, "פריסה מחדש")

    # ----- אימות -----
    print("\n" + "="*60)
    print("✅  בדיקת אימות — describe של Request__c")
    print("="*60)
    headers = {"Authorization": f"Bearer {access_token}"}
    r = requests.get(f"{instance_url}/services/data/v60.0/sobjects/Request__c/describe",
                     headers=headers, timeout=30)
    if r.status_code == 200:
        field_names = {f["name"] for f in r.json().get("fields", [])}
        check = ["AllProductsApproved__c", "LicenseId__c", "CompanyAddress__c", "GeneralRemark__c"]
        for fn in check:
            mark = "✅" if fn in field_names else "❌"
            print(f"  {mark} {fn}")
        print(f"  סה\"כ שדות ב-describe: {len(field_names)}")
    else:
        print(f"  ❌ describe נכשל: {r.status_code}")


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
