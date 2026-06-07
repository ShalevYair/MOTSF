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

ALREADY_EXISTS = ("already exists", "duplicate", "DUPLICATE_DEVELOPER_NAME", "DUPLICATE_VALUE")

def already_exists(err_str):
    return any(m.lower() in err_str.lower() for m in ALREADY_EXISTS)


# ---------------------------------------------------------------------------
# מיפוי שם לוגי → Salesforce API field name
# ---------------------------------------------------------------------------

FIELD_MAP = {
    "name":                            "Name",
    "request_cd":                      "RequestTypeCd__c",
    "company_name":                    "CompanyName__c",
    "importer_type_cd":                "ImporterTypeCd__c",
    "importer_entity_cd":              "ImporterEntityCd__c",
    "applicant_first_name":            "ApplicantFirstName__c",
    "applicant_last_name":             "ApplicantLastName__c",
    "applicant_identification_number": "ApplicantIdentificationNumber__c",
    "applicant_email":                 "ApplicantEmail__c",
    "applicant_phone_number":          "ApplicantPhoneNumber__c",
    "company_identification_number":   "CompanyIdentificationNumber__c",
    "product_cd":                      "ProductCd__c",
    "manufacturer_name":               "ManufacturerName__c",
    "classification_cd":               "ClassificationCd__c",
    "first_agent_name":                "FirstAgentName__c",
    "second_agent_name":               "SecondAgentName__c",
    "document_cd":                     "DocumentCd__c",
    "document_file_name":              "DocumentFileName__c",
    "restriction":                     "Restriction__c",
    "internal_remark":                 "InternalRemark__c",
    "general_remark":                  "GeneralRemark__c",
    "document_status_date":            "DocumentStatusDate__c",
    "document_status_cd":              "DocumentStatusCd__c",
    "document_status_comment":         "DocumentStatusComment__c",
    "status":                          "Status__c",
    "permit_id":                       "PermitId__c",
    "request_status_date":             "RequestStatusDate__c",
    "products_count":                  "ProductsCount__c",
    "documents_count":                 "DocumentsCount__c",
}


def sf_field(logical_name):
    return FIELD_MAP.get(logical_name, logical_name)


def make_item(mdapi, field_logical, required=False):
    behavior = "Required" if required else "Edit"
    return mdapi.LayoutItem(
        field=sf_field(field_logical),
        behavior=mdapi.UiBehavior(behavior),
    )


def make_section(mdapi, label, fields_left, fields_right=None):
    """
    fields_left  — רשימת שדות לעמודה שמאל
    fields_right — רשימת שדות לעמודה ימין (None = עמודה אחת)
    """
    style = "TwoColumnsTopToBottom" if fields_right is not None else "OneColumn"
    cols = [mdapi.LayoutColumn(layoutItems=[make_item(mdapi, f) for f in fields_left])]
    if fields_right is not None:
        cols.append(mdapi.LayoutColumn(layoutItems=[make_item(mdapi, f) for f in fields_right]))
    return mdapi.LayoutSection(
        label=label,
        style=mdapi.LayoutSectionStyle(style),
        layoutColumns=cols,
    )


# ---------------------------------------------------------------------------
# הגדרת Layouts
# ---------------------------------------------------------------------------

def build_submission_layout(mdapi):
    """request_submission_form — הגשת בקשה"""
    return mdapi.Layout(
        fullName="Request__c-הגשת בקשה",
        layoutSections=[
            # Name חייב להיות בכל Layout
            make_section(mdapi, "שם בקשה",
                ["name"],
                []),

            make_section(mdapi, "סוג בקשה",
                ["request_cd"],
                []),

            make_section(mdapi, "נתוני מבקש",
                ["applicant_first_name", "applicant_identification_number",
                 "applicant_phone_number", "importer_entity_cd", "company_name"],
                ["applicant_last_name", "applicant_email",
                 "importer_type_cd", "company_identification_number"]),

            make_section(mdapi, "הגדרת תוצר וסיווגים (רישיון חדש - יבואן ישיר)",
                ["product_cd", "classification_cd"],
                ["manufacturer_name"]),

            make_section(mdapi, "הוספת תוצר וסיווגים (הוספת תוצר/ים - יבואן ישיר)",
                ["product_cd", "classification_cd"],
                ["manufacturer_name"]),

            make_section(mdapi, "עדכון סיווגים לתוצר קיים (יבואן ישיר)",
                ["product_cd", "classification_cd"],
                ["manufacturer_name"]),

            make_section(mdapi, "הגדרת סוכנים תוצרים וסיווגים (רישיון חדש - יבואן עקיף)",
                ["first_agent_name", "product_cd", "classification_cd"],
                ["second_agent_name", "manufacturer_name"]),

            make_section(mdapi, "הוספת סוכנים תוצרים וסיווגים (הוספת תוצר - יבואן עקיף)",
                ["first_agent_name", "product_cd", "classification_cd"],
                ["second_agent_name", "manufacturer_name"]),

            make_section(mdapi, "עדכון סיווגים לתוצר קיים (יבואן עקיף)",
                ["first_agent_name", "product_cd", "classification_cd"],
                ["second_agent_name", "manufacturer_name"]),

            make_section(mdapi, "מסמכים",
                ["document_cd", "document_file_name"],
                []),

            make_section(mdapi, "סקירה והגשה",
                ["company_name", "importer_type_cd", "applicant_first_name"],
                ["importer_entity_cd", "request_cd", "applicant_last_name"]),
        ],
    )


def build_review_layout(mdapi):
    """request_review_form — בחינת בקשה"""
    return mdapi.Layout(
        fullName="Request__c-בחינת בקשה",
        layoutSections=[
            make_section(mdapi, "שם בקשה",
                ["name"],
                []),

            make_section(mdapi, "נתוני בקשה",
                ["applicant_first_name", "applicant_identification_number",
                 "applicant_phone_number", "company_name",
                 "importer_entity_cd", "request_cd"],
                ["applicant_last_name", "applicant_email",
                 "company_identification_number",
                 "importer_type_cd"]),

            make_section(mdapi, "תוצרים",
                ["product_cd", "classification_cd", "first_agent_name", "restriction"],
                ["manufacturer_name", "second_agent_name"]),

            make_section(mdapi, "מסמכים",
                ["document_cd", "document_file_name",
                 "document_status_cd", "document_status_comment"],
                ["document_status_date"]),

            make_section(mdapi, "החלטה",
                ["internal_remark"],
                []),

            make_section(mdapi, "הפקת רישיון",
                ["permit_id"],
                []),
        ],
    )


# ---------------------------------------------------------------------------
# יצירה
# ---------------------------------------------------------------------------

def create_layouts(mdapi):
    print("\n" + "="*60)
    print("📋  יצירת Page Layouts")
    print("="*60)
    success, failures = 0, []

    layouts = [
        ("הגשת בקשה", build_submission_layout(mdapi)),
        ("בחינת בקשה", build_review_layout(mdapi)),
    ]

    for name, layout in layouts:
        try:
            mdapi.Layout.create(layout)
            success += 1
        except Exception as e:
            if not already_exists(str(e)):
                failures.append((name, str(e)))

    print(f"\n  ✅ עברו: {success}  |  ❌ נכשלו: {len(failures)}")
    if failures:
        print("\n  כשלונות:")
        for name, err in failures:
            print(f"    ❌ {name}: {err}")


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    create_layouts(sf.mdapi)
    print("\n✅ סיום!")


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
        print("✅ התחברת!")
        run(data["instance_url"], data["access_token"])
        sys.exit(0)
    err = data.get("error", "")
    print(f"❌ [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_guard" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
