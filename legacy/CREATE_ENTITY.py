import jwt, time, requests, sys
from pathlib import Path
from simple_salesforce import Salesforce

FOLDER = Path(__file__).parent
KEY_FILE = FOLDER / "server.key"
CONFIG_FILE = FOLDER / "Agentic.txt"

# --- קריאת הקונפיג ---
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
    elif low.startswith("consumer secret"):
        cfg["consumer_secret"] = lines[i + 1]

for req in ("base_url", "username", "consumer_key"):
    if not cfg.get(req):
        sys.exit(f"❌ לא נמצא בקובץ: {req}")

private_key = KEY_FILE.read_text()
print(f"➡️  Username: {cfg['username']}")
print(f"➡️  My Domain: {cfg['base_url']}")


# ---------------------------------------------------------------------------
# המרת שם מערכתי לשם API של Salesforce
# ---------------------------------------------------------------------------

def to_api(system_name):
    """importer → Importer__c  |  request_product → RequestProduct__c"""
    return "".join(p.capitalize() for p in system_name.split("_")) + "__c"

def to_field_api(obj_system, field_system):
    field_part = "".join(p.capitalize() for p in field_system.split("_")) + "__c"
    return f"{to_api(obj_system)}.{field_part}"

def rel_name(obj_system, field_system):
    obj_part = "".join(p.capitalize() for p in obj_system.split("_"))
    field_part = "".join(p.capitalize() for p in field_system.split("_"))
    return f"{obj_part}_{field_part}"[:40]


# ---------------------------------------------------------------------------
# הגדרת ישויות
# שינויים מגרסה קודמת:
#   permit → license
#   permit_product → license_product
#   permit_agent → license_agent
#   permit_product_classification → license_product_classification
#   permit_status_log → license_status_log
#   permit_product_status_log → license_product_status_log
#   document → request_document
# ---------------------------------------------------------------------------

OBJECTS = [
    # (system_name, label_hebrew, plural_hebrew, name_field_label)
    ("importer",                          "יבואן",                    "יבואנים",                   "שם יבואן"),
    ("request",                           "בקשה",                     "בקשות",                     "שם בקשה"),
    ("request_product",                   "תוצר בבקשה",               "תוצרים בבקשה",              "שם תוצר בבקשה"),
    ("request_product_classification",    "סיווג תוצר בבקשה",         "סיווגי תוצר בבקשה",         "שם סיווג תוצר בבקשה"),
    ("request_agent",                     "סוכן בבקשה",               "סוכנים בבקשה",              "שם סוכן"),
    ("request_approval",                  "אישור בקשה",               "אישורי בקשה",               "שם אישור בקשה"),
    ("request_document",                  "מסמך בבקשה",               "מסמכים בבקשה",              "שם מסמך"),
    ("request_log",                       "לוג סטטוס בקשה",           "לוגי סטטוס בקשה",           "לוג סטטוס בקשה"),
    ("request_product_log",               "לוג סטטוס תוצר בבקשה",    "לוגי סטטוס תוצר בבקשה",    "לוג סטטוס תוצר בבקשה"),
    ("request_document_log",              "לוג סטטוס מסמך",           "לוגי סטטוס מסמך",           "לוג סטטוס מסמך"),
    ("license",                           "רישיון",                   "רישיונות",                  "מספר רישיון"),
    ("license_product",                   "תוצר ברישיון",             "תוצרים ברישיון",            "שם תוצר ברישיון"),
    ("license_agent",                     "סוכן ברישיון",             "סוכנים ברישיון",            "שם סוכן"),
    ("license_product_classification",    "סיווג תוצר ברישיון",       "סיווגי תוצר ברישיון",       "שם סיווג תוצר ברישיון"),
    ("license_status_log",                "לוג סטטוס רישיון",         "לוגי סטטוס רישיון",         "לוג סטטוס רישיון"),
    ("license_product_status_log",        "לוג סטטוס תוצר ברישיון",  "לוגי סטטוס תוצר ברישיון",  "לוג סטטוס תוצר ברישיון"),
    ("user",                              "משתמש",                    "משתמשים",                   "שם מלא"),
]


# ---------------------------------------------------------------------------
# הגדרת שדות
# עמודות: (obj, field, label, type, required, picklist_values, default, related_obj, max_len)
# types: Text / Picklist / Number / Email / Phone / LongTextArea /
#         Lookup / DateTime / Date / Checkbox / Currency / Percent / URL
# ---------------------------------------------------------------------------

_CLASSIFICATION_VALUES = (
    "L,L7,M1,M1 חשמלי,M2,M2 חשמלי,M3,M3 חשמלי,N1,N1 חשמלי,N2,N2 חשמלי,"
    "N3,N3 חשמלי,O1,O2,O3,O4,"
    "T1 טרקטור משא,T1 טרקטור משא חשמלי,T2 טרקטורון,T2 טרקטורון חשמלי,"
    "T2 רכב שטח,T2 רכב שטח חשמלי"
)

_PRODUCT_VALUES = "טויוטה,LAMBOO,FORD,מיני,מיצובישי,מרצדס,סיטרואן,סקודה,לנד רובר"

FIELDS = [
    # ---- importer ----
    ("importer", "importer_entity_cd",          "סוג ישות יבואן",                          "Picklist",     True,  "תאגיד רשום,שותפות רשומה,עוסק מורשה",                    None,       None,                          None),
    ("importer", "company_name",                "שם עוסק מורשה/תאגיד",                     "Text",         True,  None,                                                      None,       None,                          100),
    ("importer", "company_identification_number","מספר עוסק מורשה / חפ תאגיד",             "Number",       True,  None,                                                      None,       None,                          None),
    ("importer", "importer_email",              "דואל של היבואן",                           "Email",        True,  None,                                                      None,       None,                          None),
    ("importer", "importer_phone_number",       "מספר טלפון של היבואן",                    "Phone",        False, None,                                                      None,       None,                          None),
    ("importer", "importer_mobile_phone_number","מספר טלפון נייד של היבואן",               "Phone",        False, None,                                                      None,       None,                          None),
    ("importer", "status_cd",                   "קוד סטטוס",                               "Number",       True,  None,                                                      None,       None,                          None),

    # ---- request ----
    ("request",  "request_type_cd",             "סוג בקשה",                                "Picklist",     True,  "רישיון חדש,הוספת תוצר,עדכון סיווג/ים בתוצר קיים,חידוש תוצר", None, None,                         None),
    ("request",  "applicant_first_name",        "שם פרטי של מגיש הבקשה",                  "Text",         True,  None,                                                      None,       None,                          50),
    ("request",  "applicant_last_name",         "שם משפחה של מגיש הבקשה",                 "Text",         True,  None,                                                      None,       None,                          50),
    ("request",  "applicant_identification_number","מספר זהות של מגיש הבקשה",             "Number",       True,  None,                                                      None,       None,                          None),
    ("request",  "applicant_email",             "דואל של מגיש הבקשה",                      "Email",        True,  None,                                                      None,       None,                          None),
    ("request",  "applicant_phone_number",      "מספר טלפון של מגיש הבקשה",               "Phone",        True,  None,                                                      None,       None,                          None),
    ("request",  "importer_type_cd",            "סוג יבואן",                               "Picklist",     True,  "יבואן ישיר,יבואן עקיף,יבואן זעיר",                       None,       None,                          None),
    ("request",  "importer_entity_cd",          "סוג ישות יבואן",                          "Picklist",     True,  "תאגיד רשום,שותפות רשומה,עוסק מורשה",                    None,       None,                          None),
    ("request",  "company_name",                "שם עוסק מורשה/תאגיד",                     "Text",         True,  None,                                                      None,       None,                          100),
    ("request",  "company_identification_number","מספר עוסק מורשה / חפ תאגיד",             "Number",       True,  None,                                                      None,       None,                          None),
    ("request",  "company_address",             "כתובת",                                   "Text",         False, None,                                                      None,       None,                          255),
    ("request",  "internal_remark",             "הערה פנימית",                             "LongTextArea", False, None,                                                      None,       None,                          None),
    ("request",  "general_remark",              "הערה כללית",                              "LongTextArea", False, None,                                                      None,       None,                          None),
    ("request",  "license_id",                  "מספר רישיון",                             "Lookup",       False, None,                                                      None,       "license",                     None),
    ("request",  "status_cd",                   "קוד סטטוס בקשה",                          "Number",       True,  None,                                                      None,       None,                          None),
    # שדות ספירה (מעודכנים על ידי Flows)
    ("request",  "products_count",              "מספר תוצרים",                             "Number",       False, None,                                                      None,       None,                          None),
    ("request",  "documents_count",             "מספר מסמכים",                             "Number",       False, None,                                                      None,       None,                          None),
    ("request",  "request_status_date",         "תאריך עדכון סטטוס אחרון",                "DateTime",     False, None,                                                      None,       None,                          None),
    ("request",  "required_documents_attached_count","מספר מסמכי חובה מצורפים",           "Number",       False, None,                                                      None,       None,                          None),
    ("request",  "required_documents_total_count",  "סה״כ מסמכי חובה נדרשים",             "Number",       False, None,                                                      None,       None,                          None),
    # שדות חישוב/מצב
    ("request",  "all_products_approved",       "כל התוצרים מאושרים",                      "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "all_documents_approved",      "כל המסמכים מאושרים",                      "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "criminal_record_status",      "סטטוס רישום פלילי",                       "Picklist",     False, "לא נבדק,נקי,קיים רישום",                                 None,       None,                          None),
    ("request",  "payment_status",              "סטטוס תשלום אגרה",                        "Picklist",     False, "ממתין,confirmed,נכשל",                                   None,       None,                          None),
    ("request",  "license_document_path",       "מיקום מסמך הרישיון",                      "Text",         False, None,                                                      None,       None,                          500),
    ("request",  "new_expiration_date",         "תאריך תוקף חדש לחידוש",                   "Date",         False, None,                                                      None,       None,                          None),
    # כפתורי פעולה (מאופסים על ידי Flow לאחר ביצוע)
    ("request",  "submit_button",               "כפתור הגשה",                              "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "check_criminal_record_button","כפתור בדיקת רישום פלילי",                 "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "send_for_completion_button",  "כפתור החזרה להשלמה",                      "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "reject_request_button",       "כפתור דחיית בקשה",                        "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "approve_request_button_import_manager",  "כפתור אישור מנהל תחום יבוא",  "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "approve_request_button_department_manager","כפתור אישור מנהל אגף",       "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "generate_pdf_preview_button", "כפתור הפקת PDF",                          "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request",  "send_license_button",         "כפתור שידור רישיון",                      "Checkbox",     False, None,                                                      None,       None,                          None),

    # ---- request_product ----
    ("request_product", "request_id",                      "מספר בקשה",                    "Lookup",       True,  None,                                                      None,       "request",                     None),
    ("request_product", "product_cd",                      "קוד תוצר",                     "Picklist",     True,  _PRODUCT_VALUES,                                           None,       None,                          None),
    ("request_product", "manufacturer_name",               "שם יצרן",                      "Text",         False, None,                                                      None,       None,                          50),
    ("request_product", "request_agent_id",                "סוכן בבקשה",                   "Lookup",       False, None,                                                      None,       "request_agent",               None),
    ("request_product", "restriction",                     "הגבלה לתוצר",                  "LongTextArea", False, None,                                                      None,       None,                          None),
    ("request_product", "status_cd",                       "קוד סטטוס תוצר",               "Number",       True,  None,                                                      None,       None,                          None),
    ("request_product", "all_product_documents_approved",  "כל מסמכי התוצר מאושרים",       "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request_product", "active_classification_count",     "מספר סיווגים פעילים",          "Number",       False, None,                                                      None,       None,                          None),
    ("request_product", "is_duplicate_product_classification","סיווג כפול",                "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request_product", "is_duplicate_product_under_same_agent","תוצר כפול תחת אותו סוכן", "Checkbox",    False, None,                                                      None,       None,                          None),
    ("request_product", "product_count",                   "מספר תוצרים בבקשה",            "Number",       False, None,                                                      None,       None,                          None),
    # כפתורי פעולה
    ("request_product", "approve_product_button",          "כפתור אישור תוצר",             "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request_product", "send_product_for_completion_button","כפתור החזרה להשלמה",         "Checkbox",     False, None,                                                      None,       None,                          None),
    ("request_product", "reject_product_button",           "כפתור דחיית תוצר",             "Checkbox",     False, None,                                                      None,       None,                          None),

    # ---- request_product_classification ----
    ("request_product_classification", "request_product_id",       "תוצר בבקשה",           "Lookup",       True,  None,                                                      None,       "request_product",             None),
    ("request_product_classification", "classification_cd",        "קוד סיווג",             "Picklist",     False, _CLASSIFICATION_VALUES,                                    None,       None,                          None),
    ("request_product_classification", "license_classification_id","סיווג תוצר ברישיון",   "Lookup",       False, None,                                                      None,       "license_product_classification",None),
    ("request_product_classification", "is_active",                "פעיל",                  "Checkbox",     False, None,                                                      None,       None,                          None),

    # ---- request_agent ----
    ("request_agent", "first_agent_name",   "שם סוכן מורשה ראשי",  "Text",    False, None, None, None,              50),
    ("request_agent", "second_agent_name",  "שם סוכן מורשה משני",  "Text",    False, None, None, None,              50),
    ("request_agent", "license_agent_id",   "סוכן ברישיון",        "Lookup",  False, None, None, "license_agent",   None),

    # ---- request_approval ----
    ("request_approval", "request_id",      "מספר בקשה",           "Lookup",   True,  None, None, "request",  None),
    ("request_approval", "approval_cd",     "קוד אישור",           "Picklist", True,
     "אישור כלכלן,אישור תחום מוסכים,אישור תחום יבוא,אישור מנהל אגף",          None,       None,  None),
    ("request_approval", "approval_user_id","משתמש מאשר",          "Lookup",   True,  None, None, "user",     None),
    ("request_approval", "approval_date",   "תאריך ושעת אישור",    "DateTime", True,  None, None, None,       None),

    # ---- request_document ----
    ("request_document", "request_id",          "מספר בקשה",            "Lookup",       False, None,                                                      None, "request",  None),
    ("request_document", "license_id",          "מספר רישיון",          "Lookup",       False, None,                                                      None, "license",  None),
    ("request_document", "document_cd",         "קוד סוג מסמך",         "Picklist",     True,
     'מכתב בקשה חתום הכולל שם התוצר/סיווג/הנעה,תעודת התאגדות,נסח חברה עדכני למועד הגשת הבקשה,'
     'אישור מאת עו"ד על זהות מנכ"ל החברה ומורשי החתימה,צילום ת.ז מנכ"ל החברה,'
     'כתב הסכמה -לחתימת מורשי החתימה,הסכם התקשרות עם יצרן רכב לתקופה שלא תפחת מ-3 שנים,'
     'אישור הסמכת יצרן,הצהרה לקיום הסכם התקשרות עם יצרן רכב במדינת חוץ,הצהרת יצרן רכב במדינת חוץ,'
     'כתב התחייבות,תצהיר לצורך קביעת חובת היוועצות,הסדרת שירותי תחזוקה,'
     'מסמכי הון עצמי,מסמך א,מסמך ב',                                                     None, None,       None),
    ("request_document", "require_type_cd",     "סוג דרישה למסמך",      "Picklist",     True,  "חובה,רשות,לא נדרש",                                      None, None,       None),
    ("request_document", "document_path",       "מיקום שמירת הקובץ",    "Text",         True,  None,                                                      None, None,       500),
    ("request_document", "document_file_name",  "שם הקובץ",             "Text",         True,  None,                                                      None, None,       500),
    ("request_document", "status_cd",           "קוד סטטוס מסמך",       "Number",       True,  None,                                                      None, None,       None),
    ("request_document", "review_comment",      "הערת בדיקה",           "LongTextArea", False, None,                                                      None, None,       None),
    ("request_document", "added_by_role_cd",    "קוד תפקיד שהוסיף",     "Number",       False, None,                                                      None, None,       None),

    # ---- request_log ----
    ("request_log", "request_id",              "מספר בקשה",                        "Lookup",       True,  None, None, "request", None),
    ("request_log", "request_status_cd",       "קוד סטטוס בקשה",                   "Number",       True,  None, None, None,      None),
    ("request_log", "request_status_date",     "תאריך ושעה הגדרת סטטוס לבקשה",    "DateTime",     True,  None, None, None,      None),
    ("request_log", "request_status_comment",  "הערה לסטטוס הבקשה",               "LongTextArea", False, None, None, None,      None),

    # ---- request_product_log ----
    ("request_product_log", "request_product_id",           "תוצר בבקשה",                       "Lookup",       True,  None, None, "request_product", None),
    ("request_product_log", "request_product_status_cd",    "קוד סטטוס תוצר בבקשה",             "Number",       True,  None, None, None,              None),
    ("request_product_log", "request_product_status_comment","הערה לסטטוס התוצר בבקשה",         "LongTextArea", False, None, None, None,              None),
    ("request_product_log", "request_product_status_date",  "תאריך ושעה הגדרת סטטוס לתוצר",    "DateTime",     True,  None, None, None,              None),

    # ---- request_document_log ----
    ("request_document_log", "document_id",           "מסמך",                         "Lookup",       True,  None, None, "request_document", None),
    ("request_document_log", "document_status_cd",    "קוד סטטוס מסמך",               "Number",       True,  None, None, None,               None),
    ("request_document_log", "document_status_comment","הערות לסטטוס המסמך",          "LongTextArea", False, None, None, None,               None),
    ("request_document_log", "document_status_date",  "תאריך ושעה הגדרת סטטוס",      "DateTime",     True,  None, None, None,               None),

    # ---- license ----
    ("license", "applicant_first_name",           "שם פרטי של מגיש הבקשה",      "Text",     True,  None,                                          None, None,     50),
    ("license", "applicant_last_name",            "שם משפחה של מגיש הבקשה",     "Text",     True,  None,                                          None, None,     50),
    ("license", "applicant_identification_number","מספר זהות של מגיש הבקשה",    "Number",   True,  None,                                          None, None,     None),
    ("license", "applicant_email",                "דואל של מגיש הבקשה",         "Email",    True,  None,                                          None, None,     None),
    ("license", "applicant_phone_number",         "מספר טלפון של מגיש הבקשה",   "Phone",    True,  None,                                          None, None,     None),
    ("license", "importer_type_cd",               "סוג יבואן",                  "Picklist", True,  "יבואן ישיר,יבואן עקיף,יבואן זעיר",           None, None,     None),
    ("license", "importer_entity_cd",             "סוג ישות יבואן",             "Picklist", True,  "תאגיד רשום,שותפות רשומה,עוסק מורשה",         None, None,     None),
    ("license", "company_name",                   "שם עוסק מורשה/תאגיד",        "Text",     True,  None,                                          None, None,     100),
    ("license", "company_identification_number",  "מספר עוסק מורשה / חפ תאגיד", "Number",   True,  None,                                          None, None,     None),
    ("license", "create_date",                    "תאריך הקמת הרישיון",         "DateTime", True,  None,                                          None, None,     None),
    ("license", "status_cd",                      "קוד סטטוס רישיון",           "Number",   True,  None,                                          None, None,     None),
    ("license", "is_due_for_renewal",             "ממתין לחידוש",               "Checkbox", False, None,                                          None, None,     None),

    # ---- license_product ----
    ("license_product", "license_id",          "מספר רישיון",              "Lookup",   True,  None,                None, "license",          None),
    ("license_product", "product_cd",          "קוד תוצר",                 "Picklist", True,  _PRODUCT_VALUES,     None, None,               None),
    ("license_product", "manufacturer_name",   "שם יצרן",                  "Text",     True,  None,                None, None,               50),
    ("license_product", "license_agent_id",    "סוכן ברישיון",             "Lookup",   False, None,                None, "license_agent",    None),
    ("license_product", "expiration_date",     "תאריך פקיעת תוקף",         "Date",     True,  None,                None, None,               None),
    ("license_product", "status_cd",           "קוד סטטוס תוצר ברישיון",   "Number",   True,  None,                None, None,               None),

    # ---- license_agent ----
    ("license_agent", "first_agent_name",  "שם סוכן מורשה ראשי",  "Text", True,  None, None, None, 50),
    ("license_agent", "second_agent_name", "שם סוכן מורשה משני",  "Text", False, None, None, None, 50),

    # ---- license_product_classification ----
    ("license_product_classification", "product_id",        "תוצר ברישיון", "Lookup",   True,  None,                    None, "license_product", None),
    ("license_product_classification", "classification_cd", "קוד סיווג",    "Picklist", True,  _CLASSIFICATION_VALUES,  None, None,              None),

    # ---- license_status_log ----
    ("license_status_log", "license_id",         "מספר רישיון",                      "Lookup",   True,  None, None, "license", None),
    ("license_status_log", "license_status_cd",  "קוד סטטוס לרישיון",               "Number",   True,  None, None, None,      None),
    ("license_status_log", "license_status_date","תאריך ושעה הגדרת סטטוס לרישיון",  "DateTime", True,  None, None, None,      None),
    ("license_status_log", "request_id",         "מספר בקשה המקושרת לרישיון",       "Lookup",   False, None, None, "request", None),

    # ---- license_product_status_log ----
    ("license_product_status_log", "product_id",          "תוצר ברישיון",                         "Lookup",   True,  None, None, "license_product", None),
    ("license_product_status_log", "product_status_cd",   "קוד סטטוס לתוצר ברישיון",              "Number",   True,  None, None, None,              None),
    ("license_product_status_log", "product_status_date", "תאריך ושעה הגדרת סטטוס לתוצר ברישיון","DateTime", True,  None, None, None,              None),
    ("license_product_status_log", "request_id",          "מספר בקשה המקושרת לסטטוס",             "Lookup",   False, None, None, "request",         None),

    # ---- user ----
    ("user", "email",     "דואל",     "Email",    True,  None,                                                                          None, None, None),
    ("user", "role",      "תפקיד",   "Picklist", True,  "מייצג,מנהל תחום יבוא,כלכלן,תחום מוסכים,מנהל אגף א שירותי תחזוקה",          None, None, None),
    ("user", "status_cd", "קוד סטטוס","Number",   True,  None,                                                                          None, None, None),
]


# ---------------------------------------------------------------------------
# פונקציות יצירה
# ---------------------------------------------------------------------------

ALREADY_EXISTS_MARKERS = ("already exists", "duplicate", "DUPLICATE_DEVELOPER_NAME", "DUPLICATE_VALUE")

def already_exists(err_str):
    return any(m.lower() in err_str.lower() for m in ALREADY_EXISTS_MARKERS)

def make_picklist_values(mdapi, values_str, default_val):
    values = [v.strip() for v in values_str.split(",")]
    custom_values = [
        mdapi.CustomValue(fullName=v, label=v, default=(v == default_val))
        for v in values
    ]
    return mdapi.ValueSet(
        valueSetDefinition=mdapi.ValueSetValuesDefinition(sorted=False, value=custom_values)
    )


def create_objects(mdapi):
    print("\n" + "=" * 60)
    print("🏗️  שלב 1: יצירת ישויות")
    print("=" * 60)
    created = set()
    failures = []
    for system, label, plural, name_label in OBJECTS:
        api = to_api(system)
        try:
            obj = mdapi.CustomObject(
                fullName=api,
                label=label,
                pluralLabel=plural,
                nameField=mdapi.CustomField(label=name_label, type=mdapi.FieldType("Text")),
                deploymentStatus=mdapi.DeploymentStatus("Deployed"),
                sharingModel=mdapi.SharingModel("ReadWrite"),
                enableReports=True,
                enableActivities=True,
                enableBulkApi=True,
                enableSharing=True,
                enableStreamingApi=True,
            )
            mdapi.CustomObject.create(obj)
            created.add(system)
        except Exception as e:
            if already_exists(str(e)):
                created.add(system)
            else:
                failures.append((api, str(e)))
    print(f"\n  ✅ עברו: {len(created)}  |  ❌ נכשלו: {len(failures)}")
    if failures:
        print("\n  כשלונות:")
        for name, err in failures:
            print(f"    ❌ {name}: {err}")
    return created


def create_fields(mdapi, created_objects):
    print("\n" + "=" * 60)
    print("🔤  שלב 2: יצירת שדות")
    print("=" * 60)
    success = 0
    failures = []
    skipped = []

    for (obj_sys, field_sys, label, ftype, required, picklist_vals, default, related_obj, max_len) in FIELDS:
        if obj_sys not in created_objects:
            continue
        full_name = to_field_api(obj_sys, field_sys)
        try:
            kwargs = dict(fullName=full_name, label=label, required=required)

            if ftype == "Text":
                length = max_len or 255
                if length > 255:
                    kwargs.update(type=mdapi.FieldType("LongTextArea"), length=32768, visibleLines=5)
                    kwargs.pop("required")
                else:
                    kwargs.update(type=mdapi.FieldType("Text"), length=length)

            elif ftype == "LongTextArea":
                kwargs.update(type=mdapi.FieldType("LongTextArea"), length=32768, visibleLines=5)
                kwargs.pop("required")

            elif ftype == "Number":
                kwargs.update(type=mdapi.FieldType("Number"), precision=18, scale=0)

            elif ftype == "Email":
                kwargs["type"] = mdapi.FieldType("Email")

            elif ftype == "Phone":
                kwargs["type"] = mdapi.FieldType("Phone")

            elif ftype == "Date":
                kwargs["type"] = mdapi.FieldType("Date")

            elif ftype == "DateTime":
                kwargs["type"] = mdapi.FieldType("DateTime")

            elif ftype == "Checkbox":
                kwargs.update(type=mdapi.FieldType("Checkbox"), defaultValue=False)
                kwargs.pop("required")

            elif ftype == "Picklist":
                kwargs.update(type=mdapi.FieldType("Picklist"),
                               valueSet=make_picklist_values(mdapi, picklist_vals, default))

            elif ftype == "Lookup":
                kwargs.update(type=mdapi.FieldType("Lookup"),
                               referenceTo=to_api(related_obj),
                               relationshipName=rel_name(obj_sys, field_sys),
                               deleteConstraint="SetNull")
                kwargs.pop("required")

            mdapi.CustomField.create(mdapi.CustomField(**kwargs))
            success += 1
        except Exception as e:
            err_str = str(e)
            if already_exists(err_str):
                skipped.append(full_name)
            else:
                failures.append((full_name, err_str))
            # DEBUG: הדפס תמיד כדי לגלות מה נבלע
            if ftype in ("Lookup", "Checkbox"):
                print(f"  🔍 DEBUG {full_name} [{ftype}]: {err_str[:200]}")

    print(f"\n  ✅ נוצרו: {success}  |  ⏭️ קיימים: {len(skipped)}  |  ❌ נכשלו: {len(failures)}")
    if skipped:
        print(f"\n  ⏭️ דולגו (קיימים): {', '.join(skipped)}")
    if failures:
        print("\n  ❌ כשלונות:")
        for name, err in failures:
            print(f"    ❌ {name}: {err}")


def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi
    created = create_objects(mdapi)
    create_fields(mdapi, created)
    print("\n\n✅ סיום! כל הישויות והשדות עובדו.")


# ---------------------------------------------------------------------------
# אימות והפעלה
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
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30,
    )
    data = resp.json()

    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        print("   instance_url:", data.get("instance_url"))
        run(data["instance_url"], data["access_token"])
        sys.exit(0)

    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
