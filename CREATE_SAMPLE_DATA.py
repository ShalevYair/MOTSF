"""
יוצר נתוני דמו ב-Salesforce כדי שיהיה מה לראות ב-UI.

מה נוצר:
- 3 יבואנים
- 5 בקשות (בסטטוסים שונים) עם תוצרים
- 2 רישיונות פעילים

בטוח להרצה חוזרת — בודק לפי Name לפני יצירה.
"""

import jwt, time, requests, sys
from datetime import datetime, timedelta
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


def sf_dt(days_ago=0):
    """DateTime string in Salesforce format."""
    d = datetime.utcnow() - timedelta(days=days_ago)
    return d.strftime("%Y-%m-%dT%H:%M:%S.000+0000")


def upsert_record(sf_obj, name_field, name_value, data):
    """יוצר רשומה אם לא קיימת לפי name_field=name_value. מחזיר Id."""
    result = sf_obj.query(
        f"SELECT Id FROM {sf_obj.api_usage} WHERE {name_field} = '{name_value}'"
    )
    # simple_salesforce — שם האובייקט זמין דרך sf_obj.api_name
    return None  # placeholder — ראה שימוש למטה


def get_fields(instance_url, access_token, obj_api):
    """מחזיר סט שמות השדות הקיימים באובייקט."""
    headers = {"Authorization": f"Bearer {access_token}"}
    r = requests.get(
        f"{instance_url}/services/data/v60.0/sobjects/{obj_api}/describe",
        headers=headers, timeout=30,
    )
    r.raise_for_status()
    return {f["name"] for f in r.json()["fields"]}


def filter_data(data, allowed_fields):
    """מסיר שדות שלא קיימים באובייקט."""
    return {k: v for k, v in data.items() if k in allowed_fields}


def query_id(sf, obj_api, name_field, name_value):
    """שולף Id של רשומה קיימת. מחזיר None אם לא קיימת."""
    result = sf.query_all(
        f"SELECT Id FROM {obj_api} WHERE {name_field} = '{name_value}'"
    )
    records = result.get("records", [])
    return records[0]["Id"] if records else None


def create_or_skip(sf, obj_api, name_field, name_value, data, allowed_fields):
    """יוצר רשומה אם לא קיימת. מחזיר (Id, created)."""
    existing = query_id(sf, obj_api, name_field, name_value)
    if existing:
        return existing, False
    clean = filter_data(data, allowed_fields)
    result = getattr(sf, obj_api).create(clean)
    return result["id"], True


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    created_total = 0
    skipped_total = 0

    def log(obj, name, created):
        nonlocal created_total, skipped_total
        if created:
            print(f"  ✅ נוצר    {obj}: {name}")
            created_total += 1
        else:
            print(f"  ⏭  קיים    {obj}: {name}")
            skipped_total += 1

    # שליפת שדות קיימים לכל אובייקט
    print("\n🔍  שולף שדות קיימים מ-Salesforce ...")
    fields = {
        obj: get_fields(instance_url, access_token, obj)
        for obj in ("Importer__c", "Request__c", "RequestProduct__c", "Permit__c", "PermitProduct__c")
    }
    for obj, flds in fields.items():
        custom = [f for f in flds if f.endswith("__c")]
        print(f"   {obj}: {len(custom)} custom fields")

    # -------------------------------------------------------------------------
    # יבואנים
    # -------------------------------------------------------------------------
    print("\n" + "="*60)
    print("👤  יבואנים")
    print("="*60)

    importers = [
        {
            "Name": "טויוטה ישראל בע\"מ",
            "CompanyName__c": "טויוטה ישראל בע\"מ",
            "ImporterEntityCd__c": "תאגיד רשום",
            "CompanyIdentificationNumber__c": 511234567,
            "ImporterEmail__c": "info@toyota-israel.co.il",
            "ImporterPhoneNumber__c": "03-5555001",
            "Status__c": "פעיל",
        },
        {
            "Name": "פורד מוטורס ישראל",
            "CompanyName__c": "פורד מוטורס ישראל",
            "ImporterEntityCd__c": "שותפות רשומה",
            "CompanyIdentificationNumber__c": 522345678,
            "ImporterEmail__c": "contact@ford-il.co.il",
            "ImporterPhoneNumber__c": "03-5555002",
            "Status__c": "פעיל",
        },
        {
            "Name": "מרצדס בנץ ישראל",
            "CompanyName__c": "מרצדס בנץ ישראל",
            "ImporterEntityCd__c": "תאגיד רשום",
            "CompanyIdentificationNumber__c": 533456789,
            "ImporterEmail__c": "info@mercedes-il.co.il",
            "ImporterPhoneNumber__c": "03-5555003",
            "Status__c": "פעיל",
        },
    ]

    for imp in importers:
        _id, created = create_or_skip(sf, "Importer__c", "Name", imp["Name"], imp, fields["Importer__c"])
        log("Importer__c", imp["Name"], created)

    # -------------------------------------------------------------------------
    # בקשות
    # -------------------------------------------------------------------------
    print("\n" + "="*60)
    print("📋  בקשות")
    print("="*60)

    requests_data = [
        {
            "Name": "BKS-2024-001",
            "RequestTypeCd__c": "רישיון חדש",
            "ApplicantFirstName__c": "דוד",
            "ApplicantLastName__c": "לוי",
            "ApplicantIdentificationNumber__c": 123456789,
            "ApplicantEmail__c": "david.levi@toyota-israel.co.il",
            "ApplicantPhoneNumber__c": "050-1111001",
            "ImporterTypeCd__c": "יבואן ישיר",
            "ImporterEntityCd__c": "תאגיד רשום",
            "CompanyName__c": "טויוטה ישראל בע\"מ",
            "CompanyIdentificationNumber__c": 511234567,
            "Status__c": "מאושרת",
        },
        {
            "Name": "BKS-2024-002",
            "RequestTypeCd__c": "רישיון חדש",
            "ApplicantFirstName__c": "שרה",
            "ApplicantLastName__c": "כהן",
            "ApplicantIdentificationNumber__c": 234567890,
            "ApplicantEmail__c": "sarah.cohen@ford-il.co.il",
            "ApplicantPhoneNumber__c": "052-2222002",
            "ImporterTypeCd__c": "יבואן ישיר",
            "ImporterEntityCd__c": "שותפות רשומה",
            "CompanyName__c": "פורד מוטורס ישראל",
            "CompanyIdentificationNumber__c": 522345678,
            "Status__c": "ממתינה לאישור מנהל",
        },
        {
            "Name": "BKS-2024-003",
            "RequestTypeCd__c": "הוספת תוצר",
            "ApplicantFirstName__c": "יוסי",
            "ApplicantLastName__c": "אברהם",
            "ApplicantIdentificationNumber__c": 345678901,
            "ApplicantEmail__c": "yossi@mercedes-il.co.il",
            "ApplicantPhoneNumber__c": "054-3333003",
            "ImporterTypeCd__c": "יבואן ישיר",
            "ImporterEntityCd__c": "תאגיד רשום",
            "CompanyName__c": "מרצדס בנץ ישראל",
            "CompanyIdentificationNumber__c": 533456789,
            "Status__c": "בבחינת גורמי המקצוע",
        },
        {
            "Name": "BKS-2024-004",
            "RequestTypeCd__c": "עדכון סיווג/ים בתוצר קיים",
            "ApplicantFirstName__c": "רחל",
            "ApplicantLastName__c": "מזרחי",
            "ApplicantIdentificationNumber__c": 456789012,
            "ApplicantEmail__c": "rachel@toyota-israel.co.il",
            "ApplicantPhoneNumber__c": "058-4444004",
            "ImporterTypeCd__c": "יבואן עקיף",
            "ImporterEntityCd__c": "עוסק מורשה",
            "CompanyName__c": "טויוטה ישראל בע\"מ",
            "CompanyIdentificationNumber__c": 511234567,
            "Status__c": "ממתינה להשלמת נתונים/מסמכים",
        },
        {
            "Name": "BKS-2024-005",
            "RequestTypeCd__c": "חידוש תוצר",
            "ApplicantFirstName__c": "משה",
            "ApplicantLastName__c": "פרץ",
            "ApplicantIdentificationNumber__c": 567890123,
            "ApplicantEmail__c": "moshe@ford-il.co.il",
            "ApplicantPhoneNumber__c": "050-5555005",
            "ImporterTypeCd__c": "יבואן זעיר",
            "ImporterEntityCd__c": "עוסק מורשה",
            "CompanyName__c": "פורד מוטורס ישראל",
            "CompanyIdentificationNumber__c": 522345678,
            "Status__c": "נקלטה",
        },
    ]

    request_ids = {}
    for req in requests_data:
        _id, created = create_or_skip(sf, "Request__c", "Name", req["Name"], req, fields["Request__c"])
        request_ids[req["Name"]] = _id
        log("Request__c", req["Name"], created)

    # -------------------------------------------------------------------------
    # תוצרים לבקשות
    # -------------------------------------------------------------------------
    print("\n" + "="*60)
    print("🚗  תוצרים בבקשות")
    print("="*60)

    products = [
        ("BKS-2024-001", "טויוטה קאמרי 2024",  "טויוטה",  "M1",   "מאושר"),
        ("BKS-2024-001", "טויוטה קורולה 2024", "טויוטה",  "M1",   "מאושר"),
        ("BKS-2024-002", "פורד מוסטנג 2024",   "פורד",    "M1",   "בבדיקה"),
        ("BKS-2024-003", "מרצדס C300 2024",    "מרצדס",   "M1",   "בבדיקה"),
        ("BKS-2024-005", "פורד F-150 2024",    "פורד",    "N1",   "בבדיקה"),
    ]

    for req_name, prod_name, manufacturer, classification, status in products:
        req_id = request_ids.get(req_name)
        if not req_id:
            continue
        data = {
            "Name": prod_name,
            "RequestId__c": req_id,
            "ProductCd__c": manufacturer,
            "ManufacturerName__c": manufacturer,
            "Status__c": status,
        }
        _id, created = create_or_skip(sf, "RequestProduct__c", "Name", prod_name, data, fields["RequestProduct__c"])
        log("RequestProduct__c", prod_name, created)

    # -------------------------------------------------------------------------
    # רישיונות
    # -------------------------------------------------------------------------
    print("\n" + "="*60)
    print("📜  רישיונות")
    print("="*60)

    permits = [
        {
            "Name": "RIS-2024-001",
            "ApplicantFirstName__c": "דוד",
            "ApplicantLastName__c": "לוי",
            "ApplicantIdentificationNumber__c": 123456789,
            "ApplicantEmail__c": "david.levi@toyota-israel.co.il",
            "ApplicantPhoneNumber__c": "050-1111001",
            "ImporterTypeCd__c": "יבואן ישיר",
            "ImporterEntityCd__c": "תאגיד רשום",
            "CompanyName__c": "טויוטה ישראל בע\"מ",
            "CompanyIdentificationNumber__c": 511234567,
            "CreateDate__c": sf_dt(30),
            "Status__c": "פעיל",
        },
        {
            "Name": "RIS-2024-002",
            "ApplicantFirstName__c": "שרה",
            "ApplicantLastName__c": "כהן",
            "ApplicantIdentificationNumber__c": 234567890,
            "ApplicantEmail__c": "sarah.cohen@ford-il.co.il",
            "ApplicantPhoneNumber__c": "052-2222002",
            "ImporterTypeCd__c": "יבואן ישיר",
            "ImporterEntityCd__c": "שותפות רשומה",
            "CompanyName__c": "פורד מוטורס ישראל",
            "CompanyIdentificationNumber__c": 522345678,
            "CreateDate__c": sf_dt(15),
            "Status__c": "פעיל",
        },
    ]

    permit_ids = {}
    for permit in permits:
        _id, created = create_or_skip(sf, "Permit__c", "Name", permit["Name"], permit, fields["Permit__c"])
        permit_ids[permit["Name"]] = _id
        log("Permit__c", permit["Name"], created)

    # -------------------------------------------------------------------------
    # תוצרים לרישיונות
    # -------------------------------------------------------------------------
    print("\n" + "="*60)
    print("🚗  תוצרים ברישיונות")
    print("="*60)

    permit_products = [
        ("RIS-2024-001", "טויוטה קאמרי — רישיון",  "טויוטה", 30),
        ("RIS-2024-001", "טויוטה קורולה — רישיון", "טויוטה", 30),
        ("RIS-2024-002", "פורד מוסטנג — רישיון",   "פורד",   15),
    ]

    for permit_name, prod_name, manufacturer, days_ago in permit_products:
        permit_id = permit_ids.get(permit_name)
        if not permit_id:
            continue
        expiry = (datetime.utcnow() + timedelta(days=365)).strftime("%Y-%m-%d")
        data = {
            "Name": prod_name,
            "PermitId__c": permit_id,
            "ProductCd__c": manufacturer,
            "ManufacturerName__c": manufacturer,
            "ExpirationDate__c": expiry,
            "Status__c": "פעיל",
        }
        _id, created = create_or_skip(sf, "PermitProduct__c", "Name", prod_name, data, fields["PermitProduct__c"])
        log("PermitProduct__c", prod_name, created)

    # -------------------------------------------------------------------------
    # סיכום
    # -------------------------------------------------------------------------
    print(f"\n{'='*60}")
    print(f"  סיכום: ✅ נוצרו {created_total}  |  ⏭  קיימים {skipped_total}")
    print(f"\n  🔗  לצפייה ב-UI:")
    print(f"  בקשות:   {instance_url}/lightning/o/Request__c/list")
    print(f"  רישיונות: {instance_url}/lightning/o/Permit__c/list")
    print(f"  יבואנים: {instance_url}/lightning/o/Importer__c/list")
    print("\n✅ סיום!")


# ---------------------------------------------------------------------------
# אימות JWT
# ---------------------------------------------------------------------------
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
