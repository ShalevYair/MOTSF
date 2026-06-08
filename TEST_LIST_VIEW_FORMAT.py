"""
בודק איזה פורמט של שם עמודה Salesforce מקבל ב-ListView.

הסקריפט:
1. שולף את שמות השדות האמיתיים של Request__c דרך describe
2. מנסה ליצור ListView עם פורמט אחד בכל פעם
3. מדווח מה עובד ומה לא
4. מוחק את ה-ListViews שנוצרו (ניקוי)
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

OBJ = "Request__c"
TEST_FIELD = "Status__c"  # שדה custom שנרצה להציג


def get_field_names(instance_url, access_token):
    """שולף את שמות כל השדות של OBJ דרך describe."""
    headers = {"Authorization": f"Bearer {access_token}"}
    r = requests.get(
        f"{instance_url}/services/data/v60.0/sobjects/{OBJ}/describe",
        headers=headers,
        timeout=30,
    )
    r.raise_for_status()
    fields = r.json()["fields"]
    print(f"\n📊 שדות של {OBJ} ({len(fields)} סה\"כ):")
    custom = [f for f in fields if f["name"].endswith("__c")]
    for f in custom[:15]:
        print(f"   name={f['name']!r:35}  type={f['type']}")
    if len(custom) > 15:
        print(f"   ... ועוד {len(custom)-15}")
    return {f["name"] for f in fields}


def try_create(mdapi, full_name, label, columns):
    """מנסה ליצור ListView ומחזיר (success, error_msg)."""
    try:
        view = mdapi.ListView(
            fullName=full_name,
            label=label,
            filterScope=mdapi.FilterScope("Everything"),
            columns=columns,
        )
        mdapi.ListView.create(view)
        return True, None
    except Exception as e:
        err = str(e)
        if "already exists" in err.lower() or "duplicate" in err.lower():
            return True, "כבר קיים"
        return False, err[:200]


def try_delete(mdapi, full_name):
    try:
        mdapi.ListView.delete(full_name)
    except Exception:
        pass


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi

    field_names = get_field_names(instance_url, access_token)

    # פורמטים לבדיקה על השדה TEST_FIELD
    field_lower = TEST_FIELD          # Status__c
    field_upper = TEST_FIELD.upper()  # STATUS__C
    field_no_c  = TEST_FIELD[:-3]     # Status__  → לא תקין, רק כבדיקה
    field_plain = TEST_FIELD.replace("__c", "").replace("__C", "")  # Status

    formats_to_test = [
        ("mixed_case",  f"TestMixed{int(time.time())}",  [field_lower]),   # Status__c
        ("upper_case",  f"TestUpper{int(time.time())+1}", [field_upper]),  # STATUS__C
        ("plain",       f"TestPlain{int(time.time())+2}", [field_plain]),  # Status
        ("with_obj",    f"TestObj{int(time.time())+3}",   [f"{OBJ}.{field_lower}"]),  # Request__c.Status__c
        ("name_only",   f"TestName{int(time.time())+4}",  ["NAME"]),       # קונטרול — ידוע שעובד
    ]

    print(f"\n{'='*60}")
    print(f"🧪  בודק פורמטים של עמודות ({TEST_FIELD})")
    print("=" * 60)

    results = []
    for fmt_name, dev_name, columns in formats_to_test:
        full_name = f"{OBJ}.{dev_name}"
        print(f"\n  ▶  {fmt_name}: columns={columns}")
        ok, err = try_create(mdapi, full_name, f"Test {fmt_name}", columns)
        if ok:
            print(f"     ✅ הצליח!")
            try_delete(mdapi, full_name)
        else:
            print(f"     ❌ נכשל: {err}")
        results.append((fmt_name, columns[0], ok, err))

    print(f"\n{'='*60}")
    print("📋  סיכום:")
    print("=" * 60)
    for fmt_name, col_val, ok, err in results:
        status = "✅" if ok else "❌"
        print(f"  {status}  {fmt_name:15}  \"{col_val}\"")
        if not ok and err and err != "כבר קיים":
            print(f"           {err[:120]}")

    working = [r for r in results if r[2] and r[0] != "name_only"]
    if working:
        fmt_name, col_val, _, _ = working[0]
        template = col_val.replace(TEST_FIELD.replace("__c",""), "{FIELD_NO_SUFFIX}") \
                         .replace(TEST_FIELD, "{FIELD_API_NAME}") \
                         .replace(OBJ, "{OBJECT_API_NAME}")
        print(f"\n✅ פורמט עובד: \"{col_val}\"")
        print(f"   תבנית: \"{template}\"")
        print(f"\n   עדכן את CREATE_LIST_VIEWS.py:")
        print(f'   REQUEST_COLUMNS = [col.replace("X__C", ???) for col in ...]')
    else:
        print("\n⚠️  אף פורמט לא עבד — בדוק שה-Schema נוצר (הרץ CREATE_ENTITY.py)")

    print("\n✅ סיום!")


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
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        },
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
