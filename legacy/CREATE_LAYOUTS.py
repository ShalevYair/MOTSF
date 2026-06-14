# ⚠️ כיוון זה ננטש — שגיאות ידועות שלא נפתרו:
#
# 1. שדות מישויות קשורות (ProductCd__c, DocumentCd__c וכו') לא ניתן לשים
#    בתוך Page Layout של Request__c — Layout תומך רק בשדות של הישות הראשית.
#
# 2. Related Lists — ניסינו להוסיף Related Lists עם שמות הקשרים שנוצרו
#    (RequestProduct_RequestId, Document_RequestId וכו'), אבל Salesforce
#    לא מזהה אותם בפורמט זה:
#    FIELD_INTEGRITY_EXCEPTION: Cannot find related list: RequestProduct_RequestId
#    שם הקשר הנכון ל-RelatedListItem אינו ידוע ולא הצלחנו לאתר אותו.
#
# ➡️  יש לבחור כיוון אחר:
#    א) בניית LWC מותאם שמציג את הנתונים מכמה ישויות על מסך אחד
#    ב) שימוש בממשק Salesforce ידנית להגדרת Page Layouts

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

def required_name_section(mdapi):
    return mdapi.LayoutSection(
        label="שם בקשה",
        style=mdapi.LayoutSectionStyle("OneColumn"),
        layoutColumns=[mdapi.LayoutColumn(layoutItems=[
            mdapi.LayoutItem(field="Name", behavior=mdapi.UiBehavior("Required")),
        ])],
    )


def make_related_lists(mdapi):
    return [
        mdapi.RelatedListItem(relatedList="RequestProduct_RequestId"),   # תוצרים בבקשה
        mdapi.RelatedListItem(relatedList="Document_RequestId"),         # מסמכים
        mdapi.RelatedListItem(relatedList="RequestLog_RequestId"),       # לוג סטטוס
        mdapi.RelatedListItem(relatedList="RequestApproval_RequestId"),  # אישורים
    ]


def build_submission_layout(mdapi):
    """הגשת בקשה — רק שדות של Request__c.
    תוצרים/מסמכים מוצגים כ-Related Lists בתחתית.
    """
    return mdapi.Layout(
        fullName="Request__c-הגשת בקשה",
        relatedLists=make_related_lists(mdapi),
        layoutSections=[
            required_name_section(mdapi),

            make_section(mdapi, "סוג בקשה",
                ["request_cd"], []),

            make_section(mdapi, "נתוני מבקש",
                ["applicant_first_name", "applicant_identification_number",
                 "applicant_phone_number", "importer_entity_cd", "company_name"],
                ["applicant_last_name", "applicant_email",
                 "importer_type_cd", "company_identification_number"]),

            make_section(mdapi, "הערות",
                ["general_remark"], []),
        ],
    )


def build_review_layout(mdapi):
    """בחינת בקשה — רק שדות של Request__c.
    תוצרים/מסמכים מוצגים כ-Related Lists בתחתית.
    """
    return mdapi.Layout(
        fullName="Request__c-בחינת בקשה",
        relatedLists=make_related_lists(mdapi),
        layoutSections=[
            required_name_section(mdapi),

            make_section(mdapi, "נתוני בקשה",
                ["applicant_first_name", "applicant_identification_number",
                 "applicant_phone_number", "company_name",
                 "importer_entity_cd", "request_cd"],
                ["applicant_last_name", "applicant_email",
                 "company_identification_number",
                 "importer_type_cd"]),

            # תוצרים/מסמכים → Related Lists בתחתית
            make_section(mdapi, "החלטה",
                ["status", "internal_remark"],
                ["permit_id"]),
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
