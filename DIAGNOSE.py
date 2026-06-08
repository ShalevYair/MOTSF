"""
DIAGNOSE.py — בדיקת מצב הרשאות, טאבים ואפליקציה
"""
import jwt, time, requests, sys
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

def try_login(aud):
    payload = {"iss": cfg["consumer_key"], "sub": cfg["username"],
               "aud": aud, "exp": int(time.time()) + 300}
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    return requests.post(f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30)

def soql(api, headers, query):
    r = requests.get(f"{api}/query?q={quote(query)}", headers=headers, timeout=30)
    return r.json().get("records", [])


def run(instance_url, access_token):
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    api = f"{instance_url}/services/data/v60.0"

    # 1. פרטי המשתמש הנוכחי
    print("\n" + "="*60)
    print("👤  משתמש נוכחי")
    print("="*60)
    users = soql(api, headers, f"SELECT Id, Name, ProfileId, Profile.Name FROM User WHERE Username = '{cfg['username']}'")
    if users:
        u = users[0]
        print(f"  שם: {u['Name']}")
        print(f"  פרופיל: {u['Profile']['Name']} ({u['ProfileId']})")
        user_id = u["Id"]
    else:
        print("  ❌ לא נמצא"); return

    # 2. Permission Sets של המשתמש
    print("\n" + "="*60)
    print("🔑  Permission Sets מושיים למשתמש")
    print("="*60)
    ps_assigns = soql(api, headers,
        f"SELECT PermissionSet.Name, PermissionSet.IsOwnedByProfile FROM PermissionSetAssignment "
        f"WHERE AssigneeId = '{user_id}'")
    for ps in ps_assigns:
        owned = " (מהפרופיל)" if ps["PermissionSet"]["IsOwnedByProfile"] else ""
        print(f"  • {ps['PermissionSet']['Name']}{owned}")

    # 3. הרשאות אובייקטים דרך ה-PS
    print("\n" + "="*60)
    print("🛡️  הרשאות אובייקטים ב-MOTSF_Full")
    print("="*60)
    ps_records = soql(api, headers, "SELECT Id FROM PermissionSet WHERE Name = 'MOTSF_Full'")
    if ps_records:
        ps_id = ps_records[0]["Id"]
        obj_perms = soql(api, headers,
            f"SELECT SobjectType, PermissionsRead, PermissionsCreate, PermissionsEdit "
            f"FROM ObjectPermissions WHERE ParentId = '{ps_id}'")
        for op in obj_perms:
            r = "R" if op["PermissionsRead"] else "-"
            c = "C" if op["PermissionsCreate"] else "-"
            e = "E" if op["PermissionsEdit"] else "-"
            print(f"  {r}{c}{e}  {op['SobjectType']}")
    else:
        print("  ❌ Permission Set MOTSF_Full לא קיים!")

    # 4. בדיקת CustomTabs קיימים
    print("\n" + "="*60)
    print("📑  Custom Tabs קיימים ב-Salesforce")
    print("="*60)
    r = requests.get(f"{api}/query?q={quote('SELECT Id, Name, Label FROM TabDefinition ORDER BY Name')}",
                     headers=headers, timeout=30)
    tabs = r.json().get("records", [])
    motsf_tabs = [t for t in tabs if t["Name"] in
                  ("Importer__c","Request__c","Permit__c","Document__c","RequestAgent__c","PermitAgent__c")]
    if motsf_tabs:
        for t in motsf_tabs:
            print(f"  ✅ {t['Name']} — '{t['Label']}'")
    else:
        print("  ❌ אין טאבים של MOTSF!")
    print(f"\n  (סה\"כ {len(tabs)} טאבים בסיסטם)")

    # 4b. הדפסת כל הטאבים עם __c (כדי לזהות אם MOTSF נוצר בשם שונה)
    print("\n  טאבים של Custom Objects (מכילים __c):")
    custom_tabs = [t for t in tabs if "__c" in t.get("Name", "")]
    if custom_tabs:
        for t in custom_tabs:
            print(f"    • {t['Name']} — '{t.get('Label','')}'")
    else:
        print("    (אין טאבים של Custom Objects בכלל)")

    # 5. בדיקת Lightning App דרך Tooling API
    print("\n" + "="*60)
    print("⚡  Lightning App — MOTSF_Import_Manager")
    print("="*60)
    r = requests.get(
        f"{api}/tooling/query?q={quote('SELECT Id, DeveloperName, Label FROM AppDefinition')}",
        headers=headers, timeout=30)
    result = r.json()
    apps = result.get("records", []) if isinstance(result, dict) else []
    motsf_app = next((a for a in apps if a["DeveloperName"] == "MOTSF_Import_Manager"), None)
    if motsf_app:
        print(f"  ✅ קיים — Id: {motsf_app['Id']}, Label: {motsf_app['Label']}")
    else:
        print(f"  ❌ לא נמצא App בשם MOTSF_Import_Manager")
        print(f"  אפליקציות קיימות (כולן):")
        for a in apps:
            print(f"    • {a['DeveloperName']} — {a['Label']}")

    # 6. UserAppInfo — מה האפליקציה הפעילה של המשתמש
    print("\n" + "="*60)
    print("🖥️   UserAppInfo — אפליקציה פעילה למשתמש")
    print("="*60)
    q = f"SELECT AppDefinitionId, FormFactor FROM UserAppInfo WHERE UserId = '{user_id}'"
    r = requests.get(f"{api}/query?q={quote(q)}", headers=headers, timeout=30)
    app_infos = r.json().get("records", [])
    if app_infos:
        for ai in app_infos:
            print(f"  AppDefinitionId: {ai['AppDefinitionId']}  FormFactor: {ai.get('FormFactor','?')}")
    else:
        print("  (אין UserAppInfo — ברירת מחדל)")

    print("\n\n✅ סיום אבחון")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    resp = try_login(aud)
    data = resp.json()
    if resp.status_code == 200:
        run(data["instance_url"], data["access_token"])
        sys.exit(0)
    err = data.get("error", "")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
