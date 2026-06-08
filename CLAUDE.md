# MOTSF — מערכת ניהול רישיונות יבואן על Salesforce

## על הפרויקט
מערכת, בנויה על גבי Salesforce Sandbox.
כל הישויות, השדות והקונפיגורציה נוצרים דרך Salesforce Metadata API ו-REST API
באמצעות Python + `simple_salesforce`.
הקבצים יורדים על ידי המשתמש למחשב מקומי ושם הוא מריץ אותם.
המטרה זה ללמוד איך יוצרים ומעדכנים את SALESFORCE באמצעות API.

## אימות
JWT Bearer Flow — קובץ `server.key` + `Agentic.txt` (Base URL, Username, Consumer Key).

---

## לקחים טכניים חשובים

### `simple_salesforce` mdapi — לא עובד ל-CustomTab / CustomApplication
- `mdapi.CustomTab.create()` נכשל בשקט — לא יוצר כלום
- `mdapi.CustomApplication.update()` לא עדכן navItems (AppMenuItemType לא קיים)
- הפתרון: **Metadata Deploy API עם ZIP** (SOAP) — זו הדרך היחידה שעובדת

### `simple_salesforce` mdapi — שדות Lookup ו-Checkbox לא נוצרים
- `mdapi.CustomField.create()` עם `type=Lookup` נכשל בשקט
- `mdapi.CustomField.create()` עם `type=Checkbox` נכשל בשקט
- הוספת `deleteConstraint="SetNull"` לא פתרה את הבעיה
- השגיאות נבלעות בבדיקת `already_exists` — נדרש DEBUG לגלות את השגיאה המדויקת
- **סטטוס: בבדיקה** — CREATE_ENTITY.py כולל שורות DEBUG פעילות

### שדות שנוצרים תקין דרך mdapi
- Text, LongTextArea ✅
- Picklist ✅
- Number ✅
- Email, Phone ✅
- Date, DateTime ✅

### שדות שלא נוצרים דרך mdapi (בבדיקה)
- Lookup ❌
- Checkbox ❌

### Deploy API — פרטים טכניים
- Endpoint: `POST /services/Soap/m/60.0`
- תגובה: `<id>` (לא `<asyncProcessId>` — שגוי בדוקומנטציה ישנה)
- סטטוס `Queued` = תקין, צריך לבדוק עם `checkDeployStatus`
- אל תשים `<runTests/>` ב-DeployOptions — שגיאה INVALID_OPERATION

### שמות פרופילים
- REST API מחזיר: `"System Administrator"`
- Metadata API מצפה: `"Admin"` — שם שונה לגמרי!

### Tab Visibility
- `ProfileTabVisibility` ב-Metadata API דורש שהטאב **כבר קיים** לפני העדכון
- `mdapi.Profile.update()` נכשל אם מפנה לטאב שלא נוצר

### Application Visibility
- Lightning App לא מופיע ב-App Launcher ללא `applicationVisibilities` על הפרופיל
- צריך: `visible=True, default=True` ב-Profile metadata

---

## שמות ישויות — עקרון אחיד
| שם מערכתי (Python) | שם API (Salesforce) |
|---|---|
| `request` | `Request__c` |
| `request_product` | `RequestProduct__c` |
| `request_document` | `RequestDocument__c` |
| `request_product_classification` | `RequestProductClassification__c` |
| `license` | `License__c` |
| `license_product` | `LicenseProduct__c` |
| `license_agent` | `LicenseAgent__c` |
| `license_product_classification` | `LicenseProductClassification__c` |
| `license_status_log` | `LicenseStatusLog__c` |
| `license_product_status_log` | `LicenseProductStatusLog__c` |

> **שינוי מגרסה קודמת:** `permit` → `license`, `document` → `request_document`

---

## מצב שדות ב-Salesforce (נכון לסשן האחרון)

### ✅ שדות שאושרו כקיימים
- `Request__c`: StatusCd__c + כל שדות Text/Email/Phone/Picklist
- `License__c`: כל 11 השדות (ישות חדשה, נוצרה מלאה)
- `LicenseProduct__c`: ExpirationDate__c, ManufacturerName__c, ProductCd__c, StatusCd__c
- `RequestDocument__c`: DocumentCd__c, RequireTypeCd__c, StatusCd__c

### ❌ שדות חסרים (Lookup ו-Checkbox לא נוצרו)
- כל שדות `*Id__c` (Lookups) על כל הישויות
- כל שדות `*Button__c` (Checkbox) על `Request__c` ו-`RequestProduct__c`
- `AllProductsApproved__c`, `AllDocumentsApproved__c` (Checkbox) על `Request__c`
- `IsActive__c` על `RequestProductClassification__c`
- `IsDueForRenewal__c` על `License__c`
- `RequestProductClassification__c` — אפס שדות (כל שדותיו הם Lookup/Checkbox)

---

## קבצים

### CREATE_ENTITY.py ⚠️ חלקי
יוצר את כל הישויות (Custom Objects) והשדות ב-Salesforce.
17 ישויות. בטוח להרצה חוזרת.
**בעיה פתוחה:** Lookup ו-Checkbox לא נוצרים — יש שורות DEBUG פעילות.
**הצעד הבא:** להריץ, לראות שגיאת DEBUG, ולהחליט אם לתקן mdapi או לעבור ל-Deploy API.

### CREATE_FLOWS_VALIDATION.py ⏳ טיוטה
Flow ראשון: `validate_importer_small_product_absence` על `RequestProduct__c`.
**טרם הורץ** — ממתין לכך ש-Lookup `RequestId__c` יקום על `RequestProduct__c`.

### INSPECT_FIELDS.py ✅ כלי אבחון
שולף שמות ושדות מ-Salesforce. בודק 14 ישויות.

### CREATE_TABS_DEPLOY.py ⏳ בבדיקה
יוצר Custom Tabs ו-Lightning App דרך Metadata Deploy API עם ZIP.

### FIX_APP_VISIBILITY.py ✅ עובד
משייך Lightning App לפרופיל Admin + Permission Set MOTSF_Full.

### DIAGNOSE.py ✅ כלי אבחון
בודק: פרופיל, Permission Sets, הרשאות אובייקטים, Tabs, App.

### CREATE_TABS.py ❌ לא עובד
הוחלף על ידי CREATE_TABS_DEPLOY.py.

### CREATE_VIEWS.py ✅ עובד (JSON בלבד)
מייצר `views_config.json` — לא יוצר כלום ב-Salesforce.

### CREATE_LAYOUTS.py ❌ ננטש
נכשל — Page Layout לא תומך בשדות מישויות קשורות.

### BRINGOBJECTS.py
שולף רשימת כל הישויות מה-Org.

---

## אפיון עבודה (Flows)
קובץ: `אפיון טכני לרישיון יבואן - זרימות עבודה.csv`
35 זרימות עבודה על 5 ישויות.
**סטטוס:** טרם נוצרו — ממתין להשלמת שדות ה-Lookup.

### Flows לפי עדיפות
1. **ולידציות (before_save)** — הכי פשוטות, אין קריאות חיצוניות
2. **עדכוני סטטוס** — set_field + call_service
3. **התראות** — send_notification
4. **אינטגרציות חיצוניות** — רשם חברות, רשות מיסים, רישום פלילי

---

## כיוונים פתוחים לסשן הבא
1. **לפתור Lookup/Checkbox** — להריץ CREATE_ENTITY.py עם DEBUG ולראות שגיאה מדויקת
2. **לבחור גישה** — לתקן mdapi או לעבור ל-Deploy API (ZIP) לשדות
3. **לאחר שהלוקאפים קיימים** — להריץ CREATE_FLOWS_VALIDATION.py
