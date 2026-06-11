"""
CREATE_FLOWS.py
---------------
מחולל Flows — שלב 1: כל 8 הולידציות (before_save) מהאפיון.
יוצר Record-Triggered Flows דרך Metadata Deploy API (ZIP/SOAP) ומאמת דרך Tooling.

⚠️ דרישה מוקדמת: שדות ה-Lookup וה-Checkbox חייבים להתקיים —
   הרץ קודם CREATE_FIELDS_FINAL.py וודא ששלב 4 שלו ירוק.

לקחים מהסכמה בפועל (שונה מאפיון הזרימות!):
  - importer_type_cd / request_type_cd הם Picklist עם ערכים בעברית,
    לא קודים מספריים: 1=יבואן ישיר, 2=יבואן עקיף, 3=יבואן זעיר
    וכן: 1=רישיון חדש, 2=הוספת תוצר, 3=עדכון סיווג/ים בתוצר קיים, 4=חידוש תוצר
  - status_cd הוא Number
  - traversal של Lookup ב-Flow נגזר משם השדה: RequestId__c → RequestId__r
    (לא משם ה-relationshipName!)
  - product_count יושב בפועל על request_product (באפיון נרשם request_id.product_count)

בטוח להרצה חוזרת — Deploy של Flow קיים יוצר גרסה חדשה ומפעיל אותה.
"""

import jwt, time, requests, sys, zipfile, io, base64
from pathlib import Path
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

# מיפוי קודי האפיון לערכי ה-Picklist בסכמה
IMPORTER_TYPE = {1: "יבואן ישיר", 2: "יבואן עקיף", 3: "יבואן זעיר"}
REQUEST_TYPE  = {1: "רישיון חדש", 2: "הוספת תוצר", 3: "עדכון סיווג/ים בתוצר קיים", 4: "חידוש תוצר"}


# ---------------------------------------------------------------------------
# הגדרת 8 הולידציות — declarative
# condition: (leftValueReference, operator, right) כאשר right הוא
#   ("string", ערך) / ("number", ערך) / ("boolean", ערך) / ("ref", הפניה לשדה)
# ---------------------------------------------------------------------------

VALIDATION_FLOWS = [
    {
        "name": "Validate_Importer_Small_Product_Absence",
        "label": "ולידציה: יבואן זעיר ללא תוצרים",
        "object": "RequestProduct__c",
        "conditions": [
            ("$Record.RequestId__r.ImporterTypeCd__c", "EqualTo", ("string", IMPORTER_TYPE[3])),
        ],
        "logic": "and",
        "error": "יבואן זעיר אינו יכול להגדיר תוצרים",
    },
    {
        "name": "Validate_Importer_Direct_Single_Product",
        "label": "ולידציה: יבואן ישיר - תוצר יחיד",
        "object": "RequestProduct__c",
        "conditions": [
            ("$Record.RequestId__r.ImporterTypeCd__c", "EqualTo", ("string", IMPORTER_TYPE[1])),
            ("$Record.RequestId__r.RequestTypeCd__c",  "EqualTo", ("string", REQUEST_TYPE[1])),
            ("$Record.ProductCount__c",                "GreaterThan", ("number", 1)),
        ],
        "logic": "and",
        "error": "בבקשה לרישיון חדש ליבואן ישיר ניתן להגדיר תוצר אחד בלבד",
    },
    {
        "name": "Validate_Importer_Indirect_Product_Count",
        "label": "ולידציה: יבואן עקיף - כמות תוצרים",
        "object": "RequestProduct__c",
        "conditions": [
            ("$Record.RequestId__r.ImporterTypeCd__c", "EqualTo", ("string", IMPORTER_TYPE[2])),
            ("$Record.RequestId__r.RequestTypeCd__c",  "EqualTo", ("string", REQUEST_TYPE[1])),
            ("$Record.RequestId__r.RequestTypeCd__c",  "EqualTo", ("string", REQUEST_TYPE[2])),
            ("$Record.ProductCount__c",                "GreaterThan", ("number", 15)),
        ],
        "logic": "1 AND (2 OR 3) AND 4",
        "error": "ניתן להגדיר 1 עד 15 תוצרים בלבד תחת סוכן מורשה",
    },
    {
        "name": "Validate_Classification_Removal",
        "label": "ולידציה: הסרת סיווגים",
        "object": "RequestProductClassification__c",
        "conditions": [
            ("$Record.RequestProductId__r.RequestId__r.RequestTypeCd__c", "EqualTo", ("string", REQUEST_TYPE[3])),
            ("$Record.IsActive__c",                                       "EqualTo", ("boolean", False)),
            ("$Record.RequestProductId__r.ActiveClassificationCount__c",  "EqualTo", ("number", 1)),
        ],
        "logic": "and",
        "error": "לא ניתן להסיר את כל הסיווגים הקיימים בתוצר. יש להשאיר לפחות סיווג אחד בתוצר",
    },
    {
        "name": "Validate_Duplicate_Product_Classification_Direct",
        "label": "ולידציה: תוצר/סיווג כפול (יבואן ישיר)",
        "object": "RequestProduct__c",
        "conditions": [
            ("$Record.RequestId__r.ImporterTypeCd__c",          "EqualTo", ("string", IMPORTER_TYPE[1])),
            ("$Record.RequestId__r.RequestTypeCd__c",           "EqualTo", ("string", REQUEST_TYPE[2])),
            ("$Record.IsDuplicateProductClassification__c",     "EqualTo", ("boolean", True)),
        ],
        "logic": "and",
        "error": "אין לאפשר הוספת תוצר עם סיווג אחד או יותר כאשר נתוני התוצר והסיווג/ים כבר קיימים ברישיון",
    },
    {
        "name": "Validate_Duplicate_Product_Indirect",
        "label": "ולידציה: תוצר כפול (יבואן עקיף)",
        "object": "RequestProduct__c",
        "conditions": [
            ("$Record.RequestId__r.ImporterTypeCd__c",          "EqualTo", ("string", IMPORTER_TYPE[2])),
            ("$Record.RequestId__r.RequestTypeCd__c",           "EqualTo", ("string", REQUEST_TYPE[2])),
            ("$Record.IsDuplicateProductUnderSameAgent__c",     "EqualTo", ("boolean", True)),
        ],
        "logic": "and",
        "error": "לא ניתן להוסיף תוצר שכבר קיים ברישיון תחת אותו סוכן מורשה",
    },
    {
        "name": "Validate_Required_Fields_On_Submit",
        "label": "ולידציה: שדות חובה בהגשה",
        "object": "Request__c",
        "conditions": [
            ("$Record.StatusCd__c",            "EqualTo", ("number", 2)),
            ("$Record.ApplicantFirstName__c",  "IsNull",  ("boolean", True)),
        ],
        "logic": "and",
        "error": "שדה חובה: שם פרטי של מגיש הבקשה",
    },
    {
        "name": "Validate_Required_Documents_On_Submit",
        "label": "ולידציה: מסמכי חובה בהגשה",
        "object": "Request__c",
        "conditions": [
            ("$Record.StatusCd__c",                          "EqualTo",    ("number", 2)),
            ("$Record.RequiredDocumentsAttachedCount__c",    "NotEqualTo", ("ref", "$Record.RequiredDocumentsTotalCount__c")),
        ],
        "logic": "and",
        "error": "יש לצרף את כלל מסמכי החובה",
    },
]


# ---------------------------------------------------------------------------
# מחולל Flow XML
# ---------------------------------------------------------------------------

def right_value_xml(right):
    kind, val = right
    if kind == "string":
        return f"<stringValue>{escape(str(val))}</stringValue>"
    if kind == "number":
        return f"<numberValue>{float(val)}</numberValue>"
    if kind == "boolean":
        return f"<booleanValue>{str(val).lower()}</booleanValue>"
    if kind == "ref":
        return f"<elementReference>{val}</elementReference>"
    raise ValueError(kind)


def flow_xml(flow):
    conditions_xml = "\n".join(
        f"""            <conditions>
                <leftValueReference>{left}</leftValueReference>
                <operator>{op}</operator>
                <rightValue>
                    {right_value_xml(right)}
                </rightValue>
            </conditions>"""
        for (left, op, right) in flow["conditions"]
    )

    # סדר האלמנטים: אלפביתי — כנדרש בסכמת ה-Metadata API (כמו retrieve של sfdx)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
    <apiVersion>{API_VERSION}</apiVersion>
    <customErrors>
        <name>Raise_Error</name>
        <label>שגיאת ולידציה</label>
        <locationX>176</locationX>
        <locationY>288</locationY>
        <customErrorMessages>
            <errorMessage>{escape(flow["error"])}</errorMessage>
            <isFieldError>false</isFieldError>
        </customErrorMessages>
    </customErrors>
    <decisions>
        <name>Check_Conditions</name>
        <label>בדיקת תנאים</label>
        <locationX>176</locationX>
        <locationY>168</locationY>
        <defaultConnectorLabel>תקין</defaultConnectorLabel>
        <rules>
            <name>Violation</name>
            <conditionLogic>{escape(flow["logic"])}</conditionLogic>
{conditions_xml}
            <connector>
                <targetReference>Raise_Error</targetReference>
            </connector>
            <label>הפרה</label>
        </rules>
    </decisions>
    <description>{escape(flow["label"])}</description>
    <label>{escape(flow["label"])}</label>
    <processType>AutoLaunchedFlow</processType>
    <start>
        <locationX>176</locationX>
        <locationY>48</locationY>
        <connector>
            <targetReference>Check_Conditions</targetReference>
        </connector>
        <object>{flow["object"]}</object>
        <recordTriggerType>CreateAndUpdate</recordTriggerType>
        <triggerType>RecordBeforeSave</triggerType>
    </start>
    <status>Active</status>
</Flow>"""


def build_zip(flows):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        members = "\n".join(f"        <members>{f['name']}</members>" for f in flows)
        package_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
    <types>
{members}
        <name>Flow</name>
    </types>
    <version>{API_VERSION}</version>
</Package>"""
        zf.writestr("package.xml", package_xml)
        for f in flows:
            zf.writestr(f"flows/{f['name']}.flow", flow_xml(f))
    return base64.b64encode(buf.getvalue()).decode()


# ---------------------------------------------------------------------------
# Deploy + StatusCheck (התבנית שמוכחת כעובדת ב-org)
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
                errors.append((name, msg))
            if success and not errors:
                print(f"  ✅ Deploy הצליח ({comp_ok} רכיבים)")
            else:
                print(f"  {'⚠️' if success else '❌'} Deploy הסתיים: {comp_ok} הצליחו, {len(errors)} נכשלו")
                for name, msg in errors:
                    print(f"     ❌ {name}: {msg}")
                if any("active" in msg.lower() for _, msg in errors):
                    print("\n  💡 אם השגיאה על פריסת Flow פעיל:")
                    print("     Setup → Process Automation Settings → סמן")
                    print("     'Deploy processes and flows as active' והרץ שוב.")
            return success

        state = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
        print(f"  ⏳ [{attempt+1}/45] status={state}")

    print("  ❌ timeout — בדוק ב-Salesforce Setup > Deploy Status")
    return False


# ---------------------------------------------------------------------------
# אימות דרך Tooling API
# ---------------------------------------------------------------------------

def verify(instance_url, headers):
    names = ",".join(f"'{f['name']}'" for f in VALIDATION_FLOWS)
    url = f"{instance_url}/services/data/v{API_VERSION}/tooling/query"
    q = f"SELECT DeveloperName, ActiveVersionId, LatestVersionId FROM FlowDefinition WHERE DeveloperName IN ({names})"
    r = requests.get(url, headers=headers, params={"q": q}, timeout=30)
    found = {rec["DeveloperName"]: rec for rec in r.json().get("records", [])}

    all_ok = True
    for f in VALIDATION_FLOWS:
        rec = found.get(f["name"])
        if not rec:
            print(f"  ❌ {f['name']:<50} לא קיים")
            all_ok = False
        elif rec.get("ActiveVersionId"):
            print(f"  ✅ {f['name']:<50} פעיל")
        else:
            print(f"  ⚠️  {f['name']:<50} קיים אך לא פעיל (Draft)")
            all_ok = False
    return all_ok


# ---------------------------------------------------------------------------
# בדיקה מוקדמת: שדות ה-Lookup קיימים?
# ---------------------------------------------------------------------------

def preflight(instance_url, headers):
    """מוודא דרך Tooling ששדות המפתח לולידציות קיימים."""
    required = {
        "RequestProduct__c": {"RequestId", "ProductCount", "IsDuplicateProductClassification",
                              "IsDuplicateProductUnderSameAgent", "ActiveClassificationCount"},
        "RequestProductClassification__c": {"RequestProductId", "IsActive"},
        "Request__c": {"StatusCd", "ApplicantFirstName",
                       "RequiredDocumentsAttachedCount", "RequiredDocumentsTotalCount"},
    }
    url = f"{instance_url}/services/data/v{API_VERSION}/tooling/query"
    missing = []
    for obj, fields in required.items():
        r = requests.get(url, headers=headers, params={
            "q": f"SELECT DurableId FROM EntityDefinition WHERE QualifiedApiName = '{obj}'"}, timeout=30)
        ents = r.json().get("records", [])
        if not ents:
            missing.append(f"{obj} (הישות לא קיימת)")
            continue
        r2 = requests.get(url, headers=headers, params={
            "q": f"SELECT DeveloperName FROM CustomField WHERE TableEnumOrId = '{ents[0]['DurableId']}'"}, timeout=30)
        existing = {rec["DeveloperName"] for rec in r2.json().get("records", [])}
        for f in sorted(fields - existing):
            missing.append(f"{obj}.{f}__c")
    return missing


# ---------------------------------------------------------------------------
# הפעלה ראשית
# ---------------------------------------------------------------------------

def run(instance_url, access_token):
    headers = {"Authorization": f"Bearer {access_token}"}

    print("\n" + "="*60)
    print("🔎  בדיקה מוקדמת: שדות נדרשים לולידציות")
    print("="*60)
    missing = preflight(instance_url, headers)
    if missing:
        print("  ❌ שדות חסרים — הרץ קודם CREATE_FIELDS_FINAL.py:")
        for m in missing:
            print(f"     • {m}")
        sys.exit(1)
    print("  ✅ כל השדות הנדרשים קיימים")

    print("\n" + "="*60)
    print(f"📦  בניית חבילה: {len(VALIDATION_FLOWS)} Flows של ולידציה")
    print("="*60)
    zip_b64 = build_zip(VALIDATION_FLOWS)
    print(f"  ✅ ZIP נבנה ({len(zip_b64)//1024} KB)")

    print("\n" + "="*60)
    print("🚀  Deploy ל-Salesforce")
    print("="*60)
    pid = deploy(instance_url, access_token, zip_b64)
    if not pid:
        sys.exit(1)
    print(f"  asyncProcessId: {pid}")
    check_deploy(instance_url, access_token, pid)

    print("\n" + "="*60)
    print("🧪  אימות (Tooling API — FlowDefinition)")
    print("="*60)
    ok = verify(instance_url, headers)

    print("\n" + "="*60)
    if ok:
        print("🎉  כל 8 הולידציות פרוסות ופעילות!")
        print("    השלב הבא: זרימות עדכון סטטוס (on_field_change)")
    else:
        print("⚠️  יש Flows חסרים או לא פעילים — ראה פירוט למעלה.")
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
