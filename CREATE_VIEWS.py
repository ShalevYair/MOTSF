"""
יוצר views_config.json — קונפיגורציה של תצוגות עבור פרונטאנד מותאם.

הערות:
- שמות השדות כאן הם שמות לוגיים של הפרונטאנד (לא API names של Salesforce).
- הפרונטאנד אחראי למפות בין שמות אלה לשדות Salesforce בפועל.
- שדות כמו products_count / documents_count יצריכו Roll-Up Summary Fields
  או חישוב בצד הפרונטאנד.
- סוגי עמודות (badge, link) הם הנחיות רנדור לפרונטאנד בלבד.
"""

import json
from pathlib import Path

VIEWS = [
    {
        "id": "request_list_external",
        "entity": "Request__c",
        "title": "הבקשות שלי",
        "type": "table",
        "default": True,
        "columns": [
            {"field": "request_id",       "type": "link",   "width": 100},
            {"field": "request_cd",        "type": "badge",  "width": 150},
            {"field": "company_name",      "type": "text",   "width": 200},
            {"field": "importer_type_cd",  "type": "text",   "width": 150},
            {"field": "request_status_cd", "type": "badge",  "width": 150},
            {"field": "ctrl_date_insert",  "type": "date",   "width": 120},
        ],
        "sort_by": "ctrl_date_insert",
        "sort_dir": "desc",
    },
    {
        "id": "pending_requests_internal",
        "entity": "Request__c",
        "title": "בקשות ממתינות לטיפול",
        "type": "table",
        "default": True,
        "columns": [
            {"field": "request_id",          "type": "link",   "width": 100},
            {"field": "company_name",         "type": "text",   "width": 200},
            {"field": "importer_type_cd",     "type": "text",   "width": 150},
            {"field": "request_cd",           "type": "badge",  "width": 150},
            {"field": "products_count",       "type": "number", "width": 100},
            {"field": "documents_count",      "type": "number", "width": 100},
            {"field": "request_status_date",  "type": "date",   "width": 120},
        ],
        "sort_by": "request_status_date",
        "sort_dir": "asc",
    },
    {
        "id": "permit_list",
        "entity": "Permit__c",
        "title": "רישיונות יבואן",
        "type": "table",
        "default": True,
        "columns": [
            {"field": "permit_id",        "type": "link", "width": 100},
            {"field": "company_name",     "type": "text", "width": 200},
            {"field": "importer_type_cd", "type": "text", "width": 150},
            {"field": "create_date",      "type": "date", "width": 120},
        ],
        "sort_by": "create_date",
        "sort_dir": "desc",
    },
    {
        "id": "importer_list",
        "entity": "Importer__c",
        "title": "רשימת יבואנים",
        "type": "table",
        "default": True,
        "columns": [
            {"field": "importer_id",                   "type": "link", "width": 100},
            {"field": "company_name",                  "type": "text", "width": 200},
            {"field": "importer_entity_cd",            "type": "text", "width": 150},
            {"field": "company_identification_number", "type": "text", "width": 150},
        ],
        "sort_by": "company_name",
        "sort_dir": "asc",
    },
]

# מיפוי שמות לוגיים → Salesforce API names
FIELD_MAP = {
    "request_id":                   "Name",
    "request_cd":                   "RequestTypeCd__c",
    "company_name":                 "CompanyName__c",
    "importer_type_cd":             "ImporterTypeCd__c",
    "request_status_cd":            "Status__c",
    "ctrl_date_insert":             "CreatedDate",
    "request_status_date":          "TODO: RequestLog__c.RequestStatusDate__c (last log)",
    "products_count":               "TODO: Roll-Up Summary field on Request__c",
    "documents_count":              "TODO: Roll-Up Summary field on Request__c",
    "permit_id":                    "Name",
    "create_date":                  "CreateDate__c",
    "importer_id":                  "Name",
    "importer_entity_cd":           "ImporterEntityCd__c",
    "company_identification_number":"CompanyIdentificationNumber__c",
}

# ---------------------------------------------------------------------------
# טפסים
# כל סעיף: {"title", "columns": 1|2, "fields": [{"field", "span"}]}
# span = רוחב ב-grid של 12 עמודות
# ---------------------------------------------------------------------------

FORMS = [
    {
        "id": "request_submission_form",
        "entity": "Request__c",
        "title": "הגשת בקשה",
        "default": True,
        "sections": [
            {
                "title": "סוג בקשה",
                "columns": 1,
                "fields": [
                    {"field": "request_cd", "span": 12},
                ],
            },
            {
                "title": "נתוני מבקש",
                "columns": 2,
                "fields": [
                    {"field": "applicant_first_name",          "span": 6},
                    {"field": "applicant_last_name",           "span": 6},
                    {"field": "applicant_identification_number","span": 6},
                    {"field": "applicant_email",               "span": 6},
                    {"field": "applicant_phone_number",        "span": 6},
                    {"field": "importer_entity_cd",            "span": 6},
                    {"field": "importer_type_cd",              "span": 6},
                    {"field": "company_name",                  "span": 12},
                    {"field": "company_identification_number", "span": 6},
                ],
            },
            {
                "title": "הגדרת תוצר וסיווגים (רישיון חדש - יבואן ישיר)",
                "columns": 2,
                "fields": [
                    {"field": "product_cd",         "span": 6},
                    {"field": "manufacturer_name",  "span": 6},
                    {"field": "classification_cd",  "span": 12},
                ],
            },
            {
                "title": "הוספת תוצר וסיווגים (הוספת תוצר/ים - יבואן ישיר)",
                "columns": 2,
                "fields": [
                    {"field": "product_cd",         "span": 6},
                    {"field": "manufacturer_name",  "span": 6},
                    {"field": "classification_cd",  "span": 12},
                ],
            },
            {
                "title": "עדכון סיווגים לתוצר קיים (יבואן ישיר)",
                "columns": 2,
                "fields": [
                    {"field": "product_cd",         "span": 6},
                    {"field": "manufacturer_name",  "span": 6},
                    {"field": "classification_cd",  "span": 12},
                ],
            },
            {
                "title": "הגדרת סוכנים, תוצרים וסיווגים (רישיון חדש - יבואן עקיף)",
                "columns": 2,
                "fields": [
                    {"field": "first_agent_name",   "span": 6},
                    {"field": "second_agent_name",  "span": 6},
                    {"field": "product_cd",         "span": 6},
                    {"field": "manufacturer_name",  "span": 6},
                    {"field": "classification_cd",  "span": 12},
                ],
            },
            {
                "title": "הוספת סוכנים, תוצרים וסיווגים (הוספת תוצר/ים - יבואן עקיף)",
                "columns": 2,
                "fields": [
                    {"field": "first_agent_name",   "span": 6},
                    {"field": "second_agent_name",  "span": 6},
                    {"field": "product_cd",         "span": 6},
                    {"field": "manufacturer_name",  "span": 6},
                    {"field": "classification_cd",  "span": 12},
                ],
            },
            {
                "title": "עדכון סיווגים לתוצר קיים (יבואן עקיף)",
                "columns": 2,
                "fields": [
                    {"field": "first_agent_name",   "span": 6},
                    {"field": "second_agent_name",  "span": 6},
                    {"field": "product_cd",         "span": 6},
                    {"field": "manufacturer_name",  "span": 6},
                    {"field": "classification_cd",  "span": 12},
                ],
            },
            {
                "title": "מסמכים",
                "columns": 1,
                "fields": [
                    {"field": "document_cd",        "span": 6},
                    {"field": "document_file_name", "span": 6},
                ],
            },
            {
                "title": "סקירה והגשה",
                "columns": 1,
                "fields": [
                    {"field": "company_name",       "span": 12},
                    {"field": "importer_entity_cd", "span": 6},
                    {"field": "importer_type_cd",   "span": 6},
                    {"field": "request_cd",         "span": 6},
                    {"field": "applicant_first_name","span": 6},
                    {"field": "applicant_last_name", "span": 6},
                ],
            },
        ],
    },
    {
        "id": "request_review_form",
        "entity": "Request__c",
        "title": "בחינת בקשה",
        "default": True,
        "sections": [
            {
                "title": "נתוני בקשה",
                "columns": 2,
                "fields": [
                    {"field": "applicant_first_name",           "span": 6},
                    {"field": "applicant_last_name",            "span": 6},
                    {"field": "applicant_identification_number","span": 6},
                    {"field": "applicant_email",                "span": 6},
                    {"field": "applicant_phone_number",         "span": 6},
                    {"field": "company_name",                   "span": 12},
                    {"field": "company_identification_number",  "span": 6},
                    {"field": "importer_entity_cd",             "span": 6},
                    {"field": "importer_type_cd",               "span": 6},
                    {"field": "request_cd",                     "span": 6},
                ],
            },
            {
                "title": "תוצרים",
                "columns": 1,
                "fields": [
                    {"field": "product_cd",        "span": 6},
                    {"field": "manufacturer_name", "span": 6},
                    {"field": "classification_cd", "span": 12},
                    {"field": "first_agent_name",  "span": 6},
                    {"field": "second_agent_name", "span": 6},
                    {"field": "restriction",       "span": 12},
                ],
            },
            {
                "title": "מסמכים",
                "columns": 1,
                "fields": [
                    {"field": "document_cd",             "span": 6},
                    {"field": "document_file_name",      "span": 6},
                    {"field": "document_status_date",    "span": 6},
                    {"field": "document_status_cd",      "span": 6},
                    {"field": "document_status_comment", "span": 12},
                ],
            },
            {
                "title": "החלטה",
                "columns": 1,
                "fields": [
                    {"field": "internal_remark", "span": 12},
                ],
            },
            {
                "title": "הפקת רישיון",
                "columns": 1,
                "fields": [],
            },
        ],
    },
]

# ---------------------------------------------------------------------------
# כתיבה ל-JSON
# ---------------------------------------------------------------------------

output = {
    "views": VIEWS,
    "forms": FORMS,
    "field_map": FIELD_MAP,
}

out_path = Path(__file__).parent / "views_config.json"
out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"✅ נוצר: {out_path}")
print(f"   {len(VIEWS)} תצוגות, {len(FORMS)} טפסים")

# הצג TODO fields
todos = {k: v for k, v in FIELD_MAP.items() if "TODO" in v}
if todos:
    print(f"\n⚠️  שדות שדורשים יצירה ב-Salesforce לפני שימוש:")
    for field, note in todos.items():
        print(f"   {field}: {note}")
