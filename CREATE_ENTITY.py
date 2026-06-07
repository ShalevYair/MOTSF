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
    """importer → Importer__c  |  request_product → Request_Product__c"""
    return "".join(p.capitalize() for p in system_name.split("_")) + "__c"

def to_field_api(obj_system, field_system):
    """returns  Importer__c.ImporterEntityCd__c  (for fullName)"""
    field_part = "".join(p.capitalize() for p in field_system.split("_")) + "__c"
    return f"{to_api(obj_system)}.{field_part}"

def rel_name(obj_system, field_system):
    """relationship name must be unique per parent and max 40 chars"""
    obj_part = "".join(p.capitalize() for p in obj_system.split("_"))
    field_part = "".join(p.capitalize() for p in field_system.split("_"))
    name = f"{obj_part}_{field_part}"
    return name[:40]


# ---------------------------------------------------------------------------
# הגדרת ישויות
# ---------------------------------------------------------------------------

OBJECTS = [
    # (system_name, label_hebrew, plural_hebrew, name_field_label)
    ("importer",                      "יבואן",                    "יבואנים",                   "שם יבואן"),
    ("request",                       "בקשה",                     "בקשות",                     "שם בקשה"),
    ("request_product",               "תוצר בבקשה",               "תוצרים בבקשה",              "שם תוצר בבקשה"),
    ("request_product_classification","סיווג תוצר בבקשה",         "סיווגי תוצר בבקשה",         "שם סיווג תוצר בבקשה"),
    ("request_agent",                 "סוכן בבקשה",               "סוכנים בבקשה",              "שם סוכן"),
    ("request_approval",              "אישור בקשה",               "אישורי בקשה",               "שם אישור בקשה"),
    ("document",                      "מסמך",                     "מסמכים",                    "שם מסמך"),
    ("request_log",                   "לוג סטטוס בקשה",           "לוגי סטטוס בקשה",           "לוג סטטוס בקשה"),
    ("request_product_log",           "לוג סטטוס תוצר בבקשה",    "לוגי סטטוס תוצר בבקשה",    "לוג סטטוס תוצר בבקשה"),
    ("document_status_log",           "לוג סטטוס מסמך",           "לוגי סטטוס מסמך",           "לוג סטטוס מסמך"),
    ("permit",                        "רישיון",                   "רישיונות",                  "מספר רישיון"),
    ("permit_product",                "תוצר ברישיון",             "תוצרים ברישיון",            "שם תוצר ברישיון"),
    ("permit_agent",                  "סוכן ברישיון",             "סוכנים ברישיון",            "שם סוכן"),
    ("permit_product_classification", "סיווג תוצר ברישיון",       "סיווגי תוצר ברישיון",       "שם סיווג תוצר ברישיון"),
    ("permit_status_log",             "לוג סטטוס רישיון",         "לוגי סטטוס רישיון",         "לוג סטטוס רישיון"),
    ("permit_product_status_log",     "לוג סטטוס תוצר ברישיון",  "לוגי סטטוס תוצר ברישיון",  "לוג סטטוס תוצר ברישיון"),
    ("user",                          "משתמש",                    "משתמשים",                   "שם מלא"),
]


# ---------------------------------------------------------------------------
# הגדרת שדות
# כל רשומה: (obj, field, label, type, required, picklist_values, default, related_obj, max_len)
# type: Text / Picklist / Number / Email / Phone / LongTextArea / Lookup / DateTime / Date
# ---------------------------------------------------------------------------

FIELDS = [
    # importer
    ("importer","importer_entity_cd","סוג ישות יבואן","Picklist",True,"תאגיד רשום,שותפות רשומה,עוסק מורשה",None,None,None),
    ("importer","company_name","שם עוסק מורשה/תאגיד","Text",True,None,None,None,100),
    ("importer","company_identification_number","מספר עוסק מורשה / חפ תאגיד","Number",True,None,None,None,None),
    ("importer","importer_email","דואל של היבואן","Email",True,None,None,None,None),
    ("importer","importer_phone_number","מספר טלפון של היבואן","Phone",False,None,None,None,None),
    ("importer","importer_mobile_phone_number","מספר טלפון נייד של היבואן","Phone",False,None,None,None,None),
    ("importer","status","סטטוס","Picklist",True,"פעיל,לא פעיל","פעיל",None,None),

    # request
    ("request","request_type_cd","סוג בקשה","Picklist",True,"רישיון חדש,הוספת תוצר,עדכון סיווג/ים בתוצר קיים,חידוש תוצר",None,None,None),
    ("request","applicant_first_name","שם פרטי של מגיש הבקשה","Text",True,None,None,None,50),
    ("request","applicant_last_name","שם משפחה של מגיש הבקשה","Text",True,None,None,None,50),
    ("request","applicant_identification_number","מספר זהות של מגיש הבקשה","Number",True,None,None,None,None),
    ("request","applicant_email","דואל של מגיש הבקשה","Email",True,None,None,None,None),
    ("request","applicant_phone_number","מספר טלפון של מגיש הבקשה","Phone",True,None,None,None,None),
    ("request","importer_type_cd","סוג יבואן","Picklist",True,"יבואן ישיר,יבואן עקיף,יבואן זעיר",None,None,None),
    ("request","importer_entity_cd","סוג ישות יבואן","Picklist",True,"תאגיד רשום,שותפות רשומה,עוסק מורשה",None,None,None),
    ("request","company_name","שם עוסק מורשה/תאגיד","Text",True,None,None,None,100),
    ("request","company_identification_number","מספר עוסק מורשה / חפ תאגיד","Number",True,None,None,None,None),
    ("request","internal_remark","הערה פנימית","LongTextArea",False,None,None,None,None),
    ("request","general_remark","הערה כללית","LongTextArea",False,None,None,None,None),
    ("request","permit_id","מספר רישיון","Lookup",False,None,None,"permit",None),
    ("request","status","סטטוס בקשה","Picklist",True,
     "טיוטה,נקלטה,בבחינת גורמי המקצוע,ממתינה להשלמת נתונים/מסמכים,נדחתה,ממתינה לאישור מנהל,ממתינה להפקת רישיון,מאושרת",
     "טיוטה",None,None),

    # request_product
    ("request_product","request_id","מספר בקשה","Lookup",True,None,None,"request",None),
    ("request_product","product_cd","קוד תוצר","Picklist",True,"טויוטה,LAMBOO,FORD,מיני,מיצובישי,מרצדס,סיטרואן,סקודה,לנד רובר",None,None,None),
    ("request_product","manufacturer_name","שם יצרן","Text",False,None,None,None,50),
    ("request_product","request_agent_id","סוכן בבקשה","Lookup",False,None,None,"request_agent",None),
    ("request_product","restriction","הגבלה לתוצר","LongTextArea",False,None,None,None,None),
    ("request_product","status","סטטוס תוצר בבקשה","Picklist",True,
     "בבדיקה,מאושר,לא מאושר. ממתין להשלמת נתונים או מסמכים,נדחה","בבדיקה",None,None),

    # request_product_classification
    ("request_product_classification","request_product_id","תוצר בבקשה","Lookup",True,None,None,"request_product",None),
    ("request_product_classification","classification_cd","קוד סיווג","Picklist",False,
     "L,L7,M1,M1 חשמלי,M2,M2 חשמלי,M3,M3 חשמלי,N1,N1 חשמלי,N2,N2 חשמלי,N3,N3 חשמלי,O1,O2,O3,O4,"
     "T1 טרקטור משא,T1 טרקטור משא חשמלי,T2 טרקטורון,T2 טרקטורון חשמלי,T2 רכב שטח,T2 רכב שטח חשמלי",
     None,None,None),
    ("request_product_classification","permit_classification_id","סיווג תוצר ברישיון","Lookup",False,None,None,"permit_product_classification",None),

    # request_agent
    ("request_agent","first_agent_name","שם סוכן מורשה ראשי","Text",False,None,None,None,50),
    ("request_agent","second_agent_name","שם סוכן מורשה משני","Text",False,None,None,None,50),
    ("request_agent","permit_agent_id","סוכן ברישיון","Lookup",False,None,None,"permit_agent",None),

    # request_approval
    ("request_approval","request_id","מספר בקשה","Lookup",True,None,None,"request",None),
    ("request_approval","approval_cd","קוד אישור","Picklist",True,
     "אישור כלכלן,אישור תחום מוסכים,אישור תחום יבוא,אישור מנהל אגף",None,None,None),
    ("request_approval","approval_user_id","משתמש מאשר","Lookup",True,None,None,"user",None),
    ("request_approval","approval_date","תאריך ושעת אישור","DateTime",True,None,None,None,None),

    # document
    ("document","request_id","מספר בקשה","Lookup",False,None,None,"request",None),
    ("document","permit_id","מספר רישיון","Lookup",False,None,None,"permit",None),
    ("document","document_cd","קוד סוג מסמך","Picklist",True,
     'מכתב בקשה חתום הכולל שם התוצר/סיווג/הנעה,תעודת התאגדות,נסח חברה עדכני למועד הגשת הבקשה,'
     'אישור מאת עו"ד על זהות מנכ"ל החברה ומורשי החתימה,צילום ת.ז מנכ"ל החברה - יש להשתמש במונח מנכ"ל/מנהל כללי,'
     'כתב הסכמה -לחתימת מורשי החתימה,הסכם התקשרות עם יצרן רכב לתקופה שלא תפחת מ-3 שנים וללא בלעדיות נאמן למקור,'
     'אישור הסמכת יצרן,הצהרה לקיום הסכם התקשרות עם יצרן רכב במדינת חוץ,הצהרת יצרן רכב במדינת חוץ,'
     'כתב התחייבות,תצהיר לצורך קביעת חובת היוועצות,הסדרת שירותי תחזוקה,'
     'מסמכי הון עצמי המעידים כי למבקש הון עצמי כפי שנקבע בהתאם לסוג הרכב שהוא מייבא – המסמכים עוברים לבחינת ראש תחום כלכלה,'
     'מסמך א,מסמך ב',None,None,None),
    ("document","require_type_cd","סוג דרישה למסמך","Picklist",True,"חובה,רשות,לא נדרש",None,None,None),
    ("document","document_path","מיקום שמירת הקובץ ב GCP","Text",True,None,None,None,500),
    ("document","document_file_name","שם הקובץ","Text",True,None,None,None,500),
    ("document","status","סטטוס מסמך","Picklist",True,"לא מצורף,מצורף,לא מאושר,מאושר","לא מצורף",None,None),

    # request_log
    ("request_log","request_id","מספר בקשה","Lookup",True,None,None,"request",None),
    ("request_log","request_status_cd","סטטוס בקשה","Picklist",True,
     "טיוטה,נקלטה,בבחינת גורמי המקצוע,ממתינה להשלמת נתונים/מסמכים,נדחתה,ממתינה לאישור מנהל,ממתינה להפקת רישיון,מאושרת",
     None,None,None),
    ("request_log","request_status_date","תאריך ושעה הגדרת סטטוס לבקשה","DateTime",True,None,None,None,None),
    ("request_log","request_status_comment","הערה לסטטוס הבקשה","LongTextArea",False,None,None,None,None),

    # request_product_log
    ("request_product_log","request_product_id","תוצר בבקשה","Lookup",True,None,None,"request_product",None),
    ("request_product_log","request_product_status_cd","סטטוס תוצר בבקשה","Picklist",True,
     "בבדיקה,מאושר,לא מאושר. ממתין להשלמת נתונים או מסמכים,נדחה",None,None,None),
    ("request_product_log","request_product_status_comment","הערה לסטטוס התוצר בבקשה","LongTextArea",False,None,None,None,None),
    ("request_product_log","request_product_status_date","תאריך ושעה הגדרת סטטוס לתוצר בבקשה","DateTime",True,None,None,None,None),

    # document_status_log
    ("document_status_log","document_id","מסמך","Lookup",True,None,None,"document",None),
    ("document_status_log","document_status_cd","סטטוס מסמך","Picklist",True,"לא מצורף,מצורף,לא מאושר,מאושר",None,None,None),
    ("document_status_log","document_status_comment","הערות לסטטוס המסמך","LongTextArea",False,None,None,None,None),
    ("document_status_log","document_status_date","תאריך ושעה הגדרת סטטוס למסמך","DateTime",True,None,None,None,None),

    # permit
    ("permit","applicant_first_name","שם פרטי של מגיש הבקשה","Text",True,None,None,None,50),
    ("permit","applicant_last_name","שם משפחה של מגיש הבקשה","Text",True,None,None,None,50),
    ("permit","applicant_identification_number","מספר זהות של מגיש הבקשה","Number",True,None,None,None,None),
    ("permit","applicant_email","דואל של מגיש הבקשה","Email",True,None,None,None,None),
    ("permit","applicant_phone_number","מספר טלפון של מגיש הבקשה","Phone",True,None,None,None,None),
    ("permit","importer_type_cd","סוג יבואן","Picklist",True,"יבואן ישיר,יבואן עקיף,יבואן זעיר",None,None,None),
    ("permit","importer_entity_cd","סוג ישות יבואן","Picklist",True,"תאגיד רשום,שותפות רשומה,עוסק מורשה",None,None,None),
    ("permit","company_name","שם עוסק מורשה/תאגיד","Text",True,None,None,None,100),
    ("permit","company_identification_number","מספר עוסק מורשה / חפ תאגיד","Number",True,None,None,None,None),
    ("permit","create_date","תאריך הקמת הרישיון","DateTime",True,None,None,None,None),
    ("permit","status","סטטוס רישיון","Picklist",True,"פעיל,מבוטל","פעיל",None,None),

    # permit_product
    ("permit_product","permit_id","מספר רישיון","Lookup",True,None,None,"permit",None),
    ("permit_product","product_cd","קוד תוצר","Picklist",True,"טויוטה,LAMBOO,FORD,מיני,מיצובישי,מרצדס,סיטרואן,סקודה,לנד רובר",None,None,None),
    ("permit_product","manufacturer_name","שם יצרן","Text",True,None,None,None,50),
    ("permit_product","permit_agent_id","סוכן ברישיון","Lookup",False,None,None,"permit_agent",None),
    ("permit_product","expiration_date","תאריך פקיעת תוקף לתוצר","Date",True,None,None,None,None),
    ("permit_product","status","סטטוס תוצר ברישיון","Picklist",True,"הקמה,פעיל,לא פעיל","הקמה",None,None),

    # permit_agent
    ("permit_agent","first_agent_name","שם סוכן מורשה ראשי","Text",True,None,None,None,50),
    ("permit_agent","second_agent_name","שם סוכן מורשה משני","Text",False,None,None,None,50),

    # permit_product_classification
    ("permit_product_classification","product_id","תוצר ברישיון","Lookup",True,None,None,"permit_product",None),
    ("permit_product_classification","classification_cd","קוד סיווג","Picklist",True,
     "L,L7,M1,M1 חשמלי,M2,M2 חשמלי,M3,M3 חשמלי,N1,N1 חשמלי,N2,N2 חשמלי,N3,N3 חשמלי,O1,O2,O3,O4,"
     "T1 טרקטור משא,T1 טרקטור משא חשמלי,T2 טרקטורון,T2 טרקטורון חשמלי,T2 רכב שטח,T2 רכב שטח חשמלי",
     None,None,None),

    # permit_status_log
    ("permit_status_log","permit_id","מספר רישיון","Lookup",True,None,None,"permit",None),
    ("permit_status_log","permit_status_cd","קוד סטטוס לרישיון","Picklist",True,"פעיל,מבוטל",None,None,None),
    ("permit_status_log","permit_status_date","תאריך ושעה הגדרת סטטוס לרישיון","DateTime",True,None,None,None,None),
    ("permit_status_log","request_id","מספר בקשה המקושרת לרישיון","Lookup",False,None,None,"request",None),

    # permit_product_status_log
    ("permit_product_status_log","product_id","תוצר ברישיון","Lookup",True,None,None,"permit_product",None),
    ("permit_product_status_log","product_status_cd","קוד סטטוס לתוצר ברישיון","Picklist",True,"הקמה,פעיל,לא פעיל",None,None,None),
    ("permit_product_status_log","product_status_date","תאריך ושעה הגדרת סטטוס לתוצר ברישיון","DateTime",True,None,None,None,None),
    ("permit_product_status_log","request_id","מספר בקשה המקושרת לסטטוס התוצר","Lookup",False,None,None,"request",None),

    # user
    ("user","email","דואל","Email",True,None,None,None,None),
    ("user","role","תפקיד","Picklist",True,"מייצג,מנהל תחום יבוא,כלכלן,תחום מוסכים,מנהל אגף א שירותי תחזוקה",None,None,None),
    ("user","status","סטטוס","Picklist",True,"פעיל,לא פעיל","פעיל",None,None),

    # request — שדות מחושבים (מעודכנים על ידי Flows)
    ("request","products_count","מספר תוצרים","Number",False,None,None,None,None),
    ("request","documents_count","מספר מסמכים","Number",False,None,None,None,None),
    ("request","request_status_date","תאריך עדכון סטטוס אחרון","DateTime",False,None,None,None,None),
]


# ---------------------------------------------------------------------------
# פונקציות יצירה
# ---------------------------------------------------------------------------

ALREADY_EXISTS_MARKERS = ("already exists", "duplicate", "DUPLICATE_DEVELOPER_NAME", "DUPLICATE_VALUE")

def already_exists(err_str):
    return any(m.lower() in err_str.lower() for m in ALREADY_EXISTS_MARKERS)

def make_picklist_values(mdapi, values_str, default_val):
    values = [v.strip() for v in values_str.split(",")]
    custom_values = []
    for v in values:
        custom_values.append(
            mdapi.CustomValue(fullName=v, label=v, default=(v == default_val))
        )
    return mdapi.ValueSet(
        valueSetDefinition=mdapi.ValueSetValuesDefinition(
            sorted=False,
            value=custom_values
        )
    )


def create_objects(mdapi):
    print("\n" + "="*60)
    print("🏗️  שלב 1: יצירת ישויות")
    print("="*60)
    created = set()
    failures = []
    for system, label, plural, name_label in OBJECTS:
        api = to_api(system)
        try:
            obj = mdapi.CustomObject(
                fullName=api,
                label=label,
                pluralLabel=plural,
                nameField=mdapi.CustomField(
                    label=name_label,
                    type=mdapi.FieldType("Text")
                ),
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
                created.add(system)  # קיים כבר — מתייחסים כהצלחה
            else:
                failures.append((api, str(e)))
    print(f"\n  ✅ עברו: {len(created)}  |  ❌ נכשלו: {len(failures)}")
    if failures:
        print("\n  כשלונות:")
        for name, err in failures:
            print(f"    ❌ {name}: {err}")
    return created


def create_fields(mdapi, created_objects):
    print("\n" + "="*60)
    print("🔤  שלב 2: יצירת שדות")
    print("="*60)
    success = 0
    failures = []

    for (obj_sys, field_sys, label, ftype, required, picklist_vals, default, related_obj, max_len) in FIELDS:
        if obj_sys not in created_objects:
            continue
        full_name = to_field_api(obj_sys, field_sys)
        try:
            kwargs = dict(
                fullName=full_name,
                label=label,
                required=required,
            )

            if ftype == "Text":
                length = max_len or 255
                if length > 255:
                    kwargs["type"] = mdapi.FieldType("LongTextArea")
                    kwargs["length"] = 32768
                    kwargs["visibleLines"] = 5
                    kwargs.pop("required")  # LongTextArea אינו תומך ב-required
                else:
                    kwargs["type"] = mdapi.FieldType("Text")
                    kwargs["length"] = length

            elif ftype == "LongTextArea":
                kwargs["type"] = mdapi.FieldType("LongTextArea")
                kwargs["length"] = 32768
                kwargs["visibleLines"] = 5
                kwargs.pop("required")  # LongTextArea אינו תומך ב-required

            elif ftype == "Number":
                kwargs["type"] = mdapi.FieldType("Number")
                kwargs["precision"] = 18
                kwargs["scale"] = 0

            elif ftype == "Email":
                kwargs["type"] = mdapi.FieldType("Email")

            elif ftype == "Phone":
                kwargs["type"] = mdapi.FieldType("Phone")

            elif ftype == "Date":
                kwargs["type"] = mdapi.FieldType("Date")

            elif ftype == "DateTime":
                kwargs["type"] = mdapi.FieldType("DateTime")

            elif ftype == "Picklist":
                kwargs["type"] = mdapi.FieldType("Picklist")
                kwargs["valueSet"] = make_picklist_values(mdapi, picklist_vals, default)

            elif ftype == "Lookup":
                kwargs["type"] = mdapi.FieldType("Lookup")
                kwargs["referenceTo"] = to_api(related_obj)
                kwargs["relationshipName"] = rel_name(obj_sys, field_sys)
                kwargs.pop("required")

            mdapi.CustomField.create(mdapi.CustomField(**kwargs))
            success += 1
        except Exception as e:
            if not already_exists(str(e)):
                failures.append((full_name, str(e)))

    print(f"\n  ✅ עברו: {success}  |  ❌ נכשלו: {len(failures)}")
    if failures:
        print("\n  כשלונות:")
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
