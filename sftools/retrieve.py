"""
sftools.retrieve — Metadata Retrieve API (SOAP) — החצי השני של deploy.

למה זה קיים:
- לראות איך Salesforce באמת מקודד רכיב (למשל רכיב שהוסף ידנית ב-App Builder) —
  במקום לנחש פורמטים מול שגיאות deploy
- גיבוי קונפיגורציה קיימת לפני שינוי
- סנכרון שינויים ידניים חזרה לקבצי ה-JSON של הפרויקט

דפוס זהה ל-deploy (אותו endpoint SOAP):
POST /services/Soap/m/<ver> → <id> → checkRetrieveStatus (includeZip=true)
→ ZIP ב-Base64. תומך ב-wildcard: members של * (למשל כל ה-Flows).
"""

import base64
import io
import time
import zipfile

import requests

from .client import API_VERSION


def _headers(client):
    return {
        "Authorization": f"Bearer {client.access_token}",
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPAction": '""',
    }


def _soap_url(client):
    return f"{client.instance_url}/services/Soap/m/{client.api_version}"


def retrieve(client, types_to_members, api_version=API_VERSION):
    """שולח בקשת retrieve. types_to_members: {"FlexiPage": ["MOTSF_Home"], ...}
    מחזיר process id או None."""
    types_blocks = []
    for type_name, members in types_to_members.items():
        members_xml = "\n".join(f"        <met:members>{m}</met:members>" for m in members)
        types_blocks.append(f"""      <met:types>
{members_xml}
        <met:name>{type_name}</met:name>
      </met:types>""")
    types_xml = "\n".join(types_blocks)

    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader>
      <met:sessionId>{client.access_token}</met:sessionId>
    </met:SessionHeader>
  </soapenv:Header>
  <soapenv:Body>
    <met:retrieve>
      <met:retrieveRequest>
        <met:apiVersion>{api_version}</met:apiVersion>
        <met:singlePackage>true</met:singlePackage>
        <met:unpackaged>
{types_xml}
          <met:version>{api_version}</met:version>
        </met:unpackaged>
      </met:retrieveRequest>
    </met:retrieve>
  </soapenv:Body>
</soapenv:Envelope>"""

    r = requests.post(_soap_url(client), headers=_headers(client),
                      data=soap.encode("utf-8"), timeout=120)
    text = r.text
    if "<id>" in text:
        return text.split("<id>")[1].split("</id>")[0]
    print(f"  ❌ Retrieve נכשל:\n{text[:800]}")
    return None


def parse_retrieve_status(text):
    """מפרק תגובת checkRetrieveStatus.
    מחזיר (done, status, zip_b64, messages) — messages: [(fileName, problem)]."""
    done = "<done>true</done>" in text
    status = text.split("<status>")[1].split("</status>")[0] if "<status>" in text else "?"
    zip_b64 = None
    if "<zipFile>" in text:
        zip_b64 = text.split("<zipFile>")[1].split("</zipFile>")[0]
    messages = []
    for part in text.split("<messages>")[1:]:
        fname = part.split("<fileName>")[1].split("</fileName>")[0] if "<fileName>" in part else "?"
        prob = part.split("<problem>")[1].split("</problem>")[0] if "<problem>" in part else "?"
        messages.append((fname, prob))
    return done, status, zip_b64, messages


def unzip_files(zip_b64):
    """מפרק ZIP מ-Base64 לקבצים: {נתיב: תוכן טקסט}."""
    buf = io.BytesIO(base64.b64decode(zip_b64))
    files = {}
    with zipfile.ZipFile(buf) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            files[info.filename] = zf.read(info).decode("utf-8", errors="replace")
    return files


def check_retrieve(client, pid, max_attempts=45, verbose=True):
    """ממתין לסיום. מחזיר (files או None, messages)."""
    soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:met="http://soap.sforce.com/2006/04/metadata">
  <soapenv:Header>
    <met:SessionHeader>
      <met:sessionId>{client.access_token}</met:sessionId>
    </met:SessionHeader>
  </soapenv:Header>
  <soapenv:Body>
    <met:checkRetrieveStatus>
      <met:asyncProcessId>{pid}</met:asyncProcessId>
      <met:includeZip>true</met:includeZip>
    </met:checkRetrieveStatus>
  </soapenv:Body>
</soapenv:Envelope>"""

    for attempt in range(max_attempts):
        time.sleep(3)
        r = requests.post(_soap_url(client), headers=_headers(client),
                          data=soap.encode("utf-8"), timeout=120)
        done, status, zip_b64, messages = parse_retrieve_status(r.text)
        if done:
            if verbose:
                for fname, prob in messages:
                    print(f"  ⚠️  {fname}: {prob}")
            if status == "Succeeded" and zip_b64:
                return unzip_files(zip_b64), messages
            print(f"  ❌ Retrieve הסתיים בסטטוס {status}")
            return None, messages
        if verbose:
            print(f"  ⏳ [{attempt+1}/{max_attempts}] status={status}")

    print("  ❌ timeout — ה-retrieve לא הסתיים בזמן")
    return None, [("timeout", "retrieve לא הסתיים בזמן")]


def retrieve_and_wait(client, types_to_members, verbose=True):
    """מקצר: retrieve → check. מחזיר (files או None, messages)."""
    pid = retrieve(client, types_to_members)
    if not pid:
        return None, [("retrieve", "לא התקבל process id")]
    if verbose:
        print(f"  asyncProcessId: {pid}")
    return check_retrieve(client, pid, verbose=verbose)
