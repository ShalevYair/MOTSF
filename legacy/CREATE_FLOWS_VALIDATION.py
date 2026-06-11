"""
CREATE_FLOWS_VALIDATION.py
--------------------------
יוצר Record-Triggered Flows מסוג before_save (ולידציות) דרך Metadata Deploy API (ZIP).
מתחיל עם Flow אחד: validate_importer_small_product_absence
"""

import jwt, time, requests, sys, zipfile, io, base64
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
# Flow XML — validate_importer_small_product_absence
# ולידציה: יבואן זעיר אינו יכול להגדיר תוצרים
# אירוע: before_save על RequestProduct__c
# תנאי: request_id.importer_type_cd == 3
# פעולה: CustomError
# ---------------------------------------------------------------------------

FLOW_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
    <apiVersion>60.0</apiVersion>
    <description>ולידציה: יבואן זעיר אינו יכול להגדיר תוצרים</description>
    <label>Validate Importer Small Product Absence</label>
    <processType>AutoLaunchedFlow</processType>
    <start>
        <locationX>176</locationX>
        <locationY>48</locationY>
        <connector>
            <targetReference>Check_Importer_Type</targetReference>
        </connector>
        <filterLogic>and</filterLogic>
        <object>RequestProduct__c</object>
        <recordTriggerType>CreateAndUpdate</recordTriggerType>
        <triggerType>RecordBeforeSave</triggerType>
    </start>
    <decisions>
        <name>Check_Importer_Type</name>
        <label>בדיקת סוג יבואן</label>
        <locationX>176</locationX>
        <locationY>168</locationY>
        <defaultConnectorLabel>לא יבואן זעיר</defaultConnectorLabel>
        <rules>
            <name>Is_Small_Importer</name>
            <conditionLogic>and</conditionLogic>
            <conditions>
                <leftValueReference>$Record.Request__r.ImporterTypeCd__c</leftValueReference>
                <operator>EqualTo</operator>
                <rightValue>
                    <numberValue>3.0</numberValue>
                </rightValue>
            </conditions>
            <connector>
                <targetReference>Error_Small_Importer</targetReference>
            </connector>
            <label>יבואן זעיר</label>
        </rules>
    </decisions>
    <customErrors>
        <name>Error_Small_Importer</name>
        <label>שגיאת יבואן זעיר</label>
        <locationX>176</locationX>
        <locationY>288</locationY>
        <customErrorMessages>
            <errorMessage>יבואן זעיר אינו יכול להגדיר תוצרים</errorMessage>
            <isFieldError>false</isFieldError>
        </customErrorMessages>
    </customErrors>
    <status>Active</status>
</Flow>"""


def try_login(aud):
    payload = {
        "iss": cfg["consumer_key"],
        "sub": cfg["username"],
        "aud": aud,
        "exp": int(time.time()) + 300,
    }
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    return requests.post(
        f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30,
    )


def build_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        package_xml = """<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
    <types>
        <members>Validate_Importer_Small_Product_Absence</members>
        <name>Flow</name>
    </types>
    <version>60.0</version>
</Package>"""
        zf.writestr("package.xml", package_xml)
        zf.writestr("flows/Validate_Importer_Small_Product_Absence.flow", FLOW_XML)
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
        <met:rollbackOnError>true</met:rollbackOnError>
        <met:singlePackage>true</met:singlePackage>
        <met:testLevel>NoTestRun</met:testLevel>
      </met:DeployOptions>
    </met:deploy>
  </soapenv:Body>
</soapenv:Envelope>"""

    r = requests.post(
        f"{instance_url}/services/Soap/m/60.0",
        headers=headers,
        data=soap.encode("utf-8"),
        timeout=60,
    )
    text = r.text
    for tag in ("<id>", "<asyncProcessId>"):
        if tag in text:
            end_tag = tag.replace("<", "</")
            return text.split(tag)[1].split(end_tag)[0]
    print(f"  ❌ Deploy נכשל: {text[:500]}")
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

    for attempt in range(20):
        time.sleep(3)
        r = requests.post(
            f"{instance_url}/services/Soap/m/60.0",
            headers=headers,
            data=soap.encode("utf-8"),
            timeout=60,
        )
        text = r.text

        if "<done>true</done>" in text:
            success = "<success>true</success>" in text
            if success:
                print("  ✅ Deploy הצליח!")
            else:
                errors = []
                for part in text.split("<componentFailures>")[1:]:
                    msg = part.split("<problem>")[1].split("</problem>")[0] if "<problem>" in part else ""
                    name = part.split("<fullName>")[1].split("</fullName>")[0] if "<fullName>" in part else ""
                    errors.append(f"{name}: {msg}")
                print("  ❌ Deploy נכשל:")
                for e in errors[:10]:
                    print(f"     {e}")
            return success

        state = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
        print(f"  ⏳ [{attempt+1}/20] status={state}")

    print("  ❌ timeout")
    return False


def run(instance_url, access_token):
    print("\n" + "=" * 60)
    print("📦  בניית חבילת Metadata (Flow)")
    print("=" * 60)
    zip_b64 = build_zip()
    print(f"  ✅ ZIP נבנה ({len(zip_b64) // 1024} KB)")

    print("\n" + "=" * 60)
    print("🚀  Deploy ל-Salesforce")
    print("=" * 60)
    pid = deploy(instance_url, access_token, zip_b64)
    if not pid:
        return
    print(f"  asyncProcessId: {pid}")
    print("  ממתין לסיום Deploy...")

    success = check_deploy(instance_url, access_token, pid)
    if success:
        print("\n✅ Flow נוצר בהצלחה!")
        print("   Setup → Flows → Validate Importer Small Product Absence")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    resp = try_login(aud)
    data = resp.json()
    if resp.status_code == 200:
        print("✅ התחברות הצליחה!")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)
    err = data.get("error", "")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
