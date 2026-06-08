"""
משייך את האפליקציה MOTSF_Import_Manager לפרופיל System Administrator
כדי שתופיע ב-App Launcher.
"""

import jwt, time, requests, sys
from pathlib import Path
from simple_salesforce import Salesforce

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

for req in ("base_url", "username", "consumer_key"):
    if not cfg.get(req):
        sys.exit(f"❌ לא נמצא בקובץ: {req}")

private_key = KEY_FILE.read_text()


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi

    # --- שלב 1: שליפת שם הפרופיל הנוכחי ---
    me = sf.query("SELECT Profile.Name FROM User WHERE Username = '" + cfg["username"] + "'")
    profile_name = me["records"][0]["Profile"]["Name"]
    print(f"\n👤  פרופיל נוכחי: {profile_name}")

    # --- שלב 2: קריאת הפרופיל הנוכחי ---
    print(f"\n📖  קורא פרופיל '{profile_name}' ...")
    try:
        profile = mdapi.Profile.read(profile_name)
    except Exception as e:
        print(f"  ❌ נכשל לקרוא פרופיל: {e}")
        sys.exit(1)

    # --- שלב 3: בדיקה אם האפליקציה כבר משויכת ---
    app_visibilities = getattr(profile, "applicationVisibilities", None) or []
    if not isinstance(app_visibilities, list):
        app_visibilities = [app_visibilities]

    app_full_name = "MOTSF_Import_Manager"
    already_visible = any(
        getattr(av, "application", "") == app_full_name and getattr(av, "visible", False)
        for av in app_visibilities
    )

    if already_visible:
        print(f"  ✅ האפליקציה כבר מוצגת לפרופיל '{profile_name}'")
        print(f"\n  💡  אם עדיין לא מופיעה — נסה לרענן את הדפדפן (Ctrl+F5)")
        return

    # --- שלב 4: הוספת visibility לאפליקציה ---
    print(f"  ➕  מוסיף visibility ל-{app_full_name} ...")

    new_visibility = mdapi.ProfileApplicationVisibility(
        application=app_full_name,
        default=True,
        visible=True,
    )
    app_visibilities.append(new_visibility)

    try:
        profile.applicationVisibilities = app_visibilities
        mdapi.Profile.update(profile)
        print(f"  ✅ הצליח! חפש 'מנהלת תחום יבוא' ב-App Launcher")
    except Exception as e:
        print(f"  ❌ עדכון פרופיל נכשל: {e}")
        print(f"\n  💡  נסה גישה חלופית — Tooling API ...")
        assign_via_tooling(instance_url, access_token, profile_name, app_full_name)


def assign_via_tooling(instance_url, access_token, profile_name, app_full_name):
    """גישה חלופית דרך Tooling API."""
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    api = f"{instance_url}/services/data/v60.0"

    # שליפת ProfileId
    r = requests.get(f"{api}/query",
        params={"q": f"SELECT Id FROM Profile WHERE Name = '{profile_name}'"},
        headers=headers, timeout=30)
    profile_id = r.json()["records"][0]["Id"]
    print(f"  Profile Id: {profile_id}")

    # שליפת AppDefinitionId
    r2 = requests.get(f"{api}/query",
        params={"q": f"SELECT DurableId FROM AppDefinition WHERE DeveloperName = '{app_full_name}'"},
        headers=headers, timeout=30)
    records = r2.json().get("records", [])
    if not records:
        print(f"  ❌ AppDefinition לא נמצא עבור {app_full_name}")
        print(f"     וודא שהאפליקציה נוצרה ושמה תקין")
        return

    app_durable_id = records[0]["DurableId"]
    print(f"  App DurableId: {app_durable_id}")

    # בדיקה אם כבר קיים AppProfileMember
    r3 = requests.get(f"{api}/query",
        params={"q": f"SELECT Id FROM AppMenuItem WHERE ApplicationId = '{app_durable_id}'"},
        headers=headers, timeout=30)
    print(f"  AppMenuItems: {r3.json()}")

    print(f"\n  💡  לא ניתן לעדכן Profile Application Visibility דרך Tooling API.")
    print(f"      פתרון ידני: Setup → Apps → App Manager → MOTSF_Import_Manager → Edit → Profiles → הוסף System Administrator")


print("=" * 60)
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
