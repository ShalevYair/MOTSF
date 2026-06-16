"""
sftools.deploy — Metadata Deploy API עם ZIP (SOAP).

הדרך היחידה שמוכחת כעובדת ליצירת: CustomField (Lookup/Checkbox), CustomTab,
CustomApplication, Flow. ה-mdapi של simple_salesforce נכשל בשקט על חלקם.

לקחים מוטמעים:
- התגובה מכילה <id> (לא <asyncProcessId> כמו בדוקומנטציה ישנה)
- אסור <runTests/> ב-DeployOptions — INVALID_OPERATION
- סטטוס Queued תקין — ממשיכים לבדוק עם checkDeployStatus
"""

import base64
import io
import time
import zipfile

import requests

from .client import API_VERSION


def build_zip(files):
    """files: dict של {נתיב בתוך ה-ZIP: תוכן}. מחזיר Base64."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return base64.b64encode(buf.getvalue()).decode()


def package_xml(types_to_members, api_version=API_VERSION):
    """בונה package.xml. types_to_members: {"CustomObject": [...], "Flow": [...]}"""
    blocks = []
    for type_name, members in types_to_members.items():
        members_xml = "\n".join(f"        <members>{m}</members>" for m in members)
        blocks.append(f"    <types>\n{members_xml}\n        <name>{type_name}</name>\n    </types>")
    body = "\n".join(blocks)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Package xmlns="http://soap.sforce.com/2006/04/metadata">
{body}
    <version>{api_version}</version>
</Package>"""


def deploy(client, zip_b64, rollback_on_error=False):
    """שולח deploy. מחזיר process id או None."""
    headers = {
        "Authorization": f"Bearer {client.access_token}",
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPAction": '""',
    }
    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader>
      <met:sessionId>{client.access_token}</met:sessionId>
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
        <met:rollbackOnError>{str(rollback_on_error).lower()}</met:rollbackOnError>
        <met:singlePackage>true</met:singlePackage>
        <met:testLevel>NoTestRun</met:testLevel>
      </met:DeployOptions>
    </met:deploy>
  </soapenv:Body>
</soapenv:Envelope>"""

    r = requests.post(f"{client.instance_url}/services/Soap/m/{client.api_version}",
                      headers=headers, data=soap.encode("utf-8"), timeout=120)
    text = r.text
    for tag in ("<id>", "<asyncProcessId>"):
        if tag in text:
            end_tag = tag.replace("<", "</")
            return text.split(tag)[1].split(end_tag)[0]
    print(f"  ❌ Deploy נכשל:\n{text[:800]}")
    return None


def check_deploy(client, pid, max_attempts=45, verbose=True):
    """ממתין לסיום ה-deploy. מחזיר (success, [(component, problem)])."""
    headers = {
        "Authorization": f"Bearer {client.access_token}",
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPAction": '""',
    }
    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader>
      <met:sessionId>{client.access_token}</met:sessionId>
    </met:SessionHeader>
  </soapenv:Header>
  <soapenv:Body>
    <met:checkDeployStatus>
      <met:asyncProcessId>{pid}</met:asyncProcessId>
      <met:includeDetails>true</met:includeDetails>
    </met:checkDeployStatus>
  </soapenv:Body>
</soapenv:Envelope>"""

    for attempt in range(max_attempts):
        time.sleep(4)
        r = requests.post(f"{client.instance_url}/services/Soap/m/{client.api_version}",
                          headers=headers, data=soap.encode("utf-8"), timeout=60)
        text = r.text

        if "<done>true</done>" in text:
            success = "<success>true</success>" in text
            comp_ok = text.count("<componentSuccesses>")
            errors = []
            for part in text.split("<componentFailures>")[1:]:
                msg = (part.split("<problem>")[1].split("</problem>")[0]
                       if "<problem>" in part else "")
                name = (part.split("<fullName>")[1].split("</fullName>")[0]
                        if "<fullName>" in part else "")
                errors.append((name, msg))
            if verbose:
                if success and not errors:
                    print(f"  ✅ Deploy הצליח ({comp_ok} רכיבים)")
                else:
                    mark = "⚠️" if success else "❌"
                    print(f"  {mark} Deploy הסתיים: {comp_ok} הצליחו, {len(errors)} נכשלו")
                    for name, msg in errors:
                        print(f"     ❌ {name}: {msg}")
            return success, errors

        if verbose:
            state = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
            print(f"  ⏳ [{attempt+1}/{max_attempts}] status={state}")

    print("  ❌ timeout — בדוק ב-Salesforce Setup > Deploy Status")
    return False, [("timeout", "deploy לא הסתיים בזמן")]


def deploy_and_wait(client, files, verbose=True):
    """מקצר: build_zip → deploy → check. מחזיר (success, errors)."""
    zip_b64 = build_zip(files)
    if verbose:
        print(f"  📦 ZIP נבנה ({len(zip_b64)//1024} KB, {len(files)} קבצים)")
    pid = deploy(client, zip_b64)
    if not pid:
        return False, [("deploy", "לא התקבל process id")]
    if verbose:
        print(f"  asyncProcessId: {pid}")
    return check_deploy(client, pid, verbose=verbose)


def warn_silent_failures(client, deployed_types, verify_fn=None):
    """מזהה כשלים שקטים אחרי deploy שהסתיים "בהצלחה".

    deployed_types: dict של {"Flow": ["Name1", ...], "CustomField": ["Obj__c.Field__c", ...]}
    verify_fn: פונקציה אופציונלית (client, type_name, members) → set of missing — לוגיקה מותאמת.

    מחזיר רשימת (type, member) שלא נמצאו לאחר ה-deploy.
    """
    missing = []

    for type_name, members in deployed_types.items():
        if type_name == "Flow":
            names_in = ",".join(f"'{m}'" for m in members)
            found = {r["DeveloperName"] for r in client.tooling_query(
                f"SELECT DeveloperName FROM FlowDefinition WHERE DeveloperName IN ({names_in})"
            ) or []}
            for m in members:
                if m not in found:
                    missing.append((type_name, m))

        elif type_name == "CustomField":
            # פורמט: Obj__c.Field__c
            by_obj = {}
            for m in members:
                obj, field = m.split(".", 1)
                by_obj.setdefault(obj, []).append(field)
            for obj, fields in by_obj.items():
                # שני שלבים (כמו inventory.py) — semi-join על TableEnumOrId
                # לא נתמך ב-Tooling API ומחזיר 400. קודם DurableId, ואז שאילתה ישירה.
                ents = client.tooling_query(
                    f"SELECT DurableId FROM EntityDefinition "
                    f"WHERE QualifiedApiName = '{obj}'") or []
                if not ents:
                    continue
                rows = client.tooling_query(
                    f"SELECT DeveloperName FROM CustomField "
                    f"WHERE TableEnumOrId = '{ents[0]['DurableId']}'"
                ) or []
                found = {r["DeveloperName"] + "__c" for r in rows}
                for f in fields:
                    if f not in found:
                        missing.append((type_name, f"{obj}.{f}"))

        elif verify_fn:
            extra = verify_fn(client, type_name, members)
            missing.extend((type_name, m) for m in extra)

    if missing:
        print(f"\n  ⚠️  כשל שקט זוהה — {len(missing)} רכיבים לא קיימים למרות deploy 'מוצלח':")
        for t, m in missing:
            print(f"     ⚠️  {t}: {m}")
    return missing
