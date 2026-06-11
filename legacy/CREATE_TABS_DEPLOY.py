"""
CREATE_TABS_DEPLOY.py
---------------------
יוצר Custom Tabs ו-Lightning App דרך Metadata Deploy API (ZIP).
זו הדרך הנכונה — mdapi.create() לא עובד ל-CustomTab.
"""

import jwt, time, requests, sys, zipfile, io, base64
from pathlib import Path
from urllib.parse import quote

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

TABS = [
    ("Importer__c",     "יבואנים"),
    ("Request__c",      "בקשות"),
    ("Permit__c",       "רישיונות"),
    ("Document__c",     "מסמכים"),
    ("RequestAgent__c", "סוכנים בבקשות"),
    ("PermitAgent__c",  "סוכנים ברישיונות"),
]

APP_NAME  = "MOTSF_Import_Manager"
APP_LABEL = "מנהלת תחום יבוא"


def try_login(aud):
    payload = {"iss": cfg["consumer_key"], "sub": cfg["username"],
               "aud": aud, "exp": int(time.time()) + 300}
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    return requests.post(f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30)


def build_zip(instance_url, access_token):
    """בונה ZIP עם CustomTab + CustomApplication metadata"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:

        # package.xml
        tab_members = "\n".join(f"        <members>{obj}</members>" for obj, _ in TABS)
        package_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
    <types>
        <members>*</members>
        <name>CustomTab</name>
    </types>
    <types>
        <members>{APP_NAME}</members>
        <name>CustomApplication</name>
    </types>
    <version>60.0</version>
</Package>"""
        zf.writestr("package.xml", package_xml)

        # Custom Tab לכל ישות — motif מ-Salesforce standard values
        MOTIFS = ["Custom74", "Custom85", "Custom13", "Custom14", "Custom53", "Custom21"]
        for i, (obj, label) in enumerate(TABS):
            motif = MOTIFS[i % len(MOTIFS)]
            tab_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomTab xmlns="http://soap.sforce.com/2006/04/metadata">
    <customObject>true</customObject>
    <label>{label}</label>
    <motif>{motif}: {motif}</motif>
</CustomTab>"""
            zf.writestr(f"tabs/{obj}.tab", tab_xml)

        # Lightning App
        tab_refs = "\n".join(
            f"    <tabs>{obj}</tabs>" for _, obj in [("", "standard-home")] + [(None, obj) for obj, _ in TABS]
        )
        app_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomApplication xmlns="http://soap.sforce.com/2006/04/metadata">
    <defaultLandingTab>standard-home</defaultLandingTab>
    <description>מסך ראשי למנהלת תחום יבוא</description>
    <formFactors>Large</formFactors>
    <isNavAutoTempTabsDisabled>false</isNavAutoTempTabsDisabled>
    <isNavPersonalizationDisabled>false</isNavPersonalizationDisabled>
    <label>{APP_LABEL}</label>
    <navType>Standard</navType>
{tab_refs}
    <uiType>Lightning</uiType>
</CustomApplication>"""
        zf.writestr(f"applications/{APP_NAME}.app", app_xml)

    return base64.b64encode(buf.getvalue()).decode()


def deploy(instance_url, access_token, zip_b64):
    """שולח deploy request ל-Metadata API"""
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
    # חילוץ asyncProcessId
    text = r.text
    # Salesforce מחזיר <id> (לא <asyncProcessId>)
    for tag in ("<id>", "<asyncProcessId>"):
        if tag in text:
            end_tag = tag.replace("<", "</")
            return text.split(tag)[1].split(end_tag)[0]
    print(f"  ❌ Deploy נכשל: {text[:500]}")
    return None


def check_deploy(instance_url, access_token, pid):
    """בודק סטטוס deploy"""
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
        r = requests.post(f"{instance_url}/services/Soap/m/60.0",
                          headers=headers, data=soap.encode("utf-8"), timeout=60)
        text = r.text

        if "<done>true</done>" in text:
            success = "<success>true</success>" in text
            if success:
                print("  ✅ Deploy הצליח!")
            else:
                # חילוץ שגיאות
                errors = []
                for part in text.split("<componentFailures>")[1:]:
                    msg = part.split("<problem>")[1].split("</problem>")[0] if "<problem>" in part else ""
                    name = part.split("<fullName>")[1].split("</fullName>")[0] if "<fullName>" in part else ""
                    errors.append(f"{name}: {msg}")
                print(f"  ❌ Deploy נכשל:")
                for e in errors[:10]:
                    print(f"     {e}")
            return success

        done_val = text.split("<done>")[1].split("</done>")[0] if "<done>" in text else "?"
        state = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
        print(f"  ⏳ [{attempt+1}/20] status={state}, done={done_val}")

    print("  ❌ timeout")
    return False


def run(instance_url, access_token):
    print("\n" + "="*60)
    print("📦  בניית חבילת Metadata")
    print("="*60)
    zip_b64 = build_zip(instance_url, access_token)
    print(f"  ✅ ZIP נבנה ({len(zip_b64)//1024} KB)")

    print("\n" + "="*60)
    print("🚀  Deploy ל-Salesforce")
    print("="*60)
    pid = deploy(instance_url, access_token, zip_b64)
    if not pid:
        return
    print(f"  asyncProcessId: {pid}")
    print("  ממתין לסיום Deploy...")

    success = check_deploy(instance_url, access_token, pid)

    if success:
        print("\n\n✅ סיום!")
        print("   רענן את הדפדפן ועבור ל-App Launcher → 'מנהלת תחום יבוא'")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    resp = try_login(aud)
    data = resp.json()
    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)
    err = data.get("error", "")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
