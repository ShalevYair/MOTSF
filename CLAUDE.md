# MOTSF — מערכת ניהול רישיונות יבואן על Salesforce

## ✅ אבן דרך (2026-06-10): השלב הראשון הושלם במלואו
`python sf.py all` רץ מקצה לקצה בהצלחה מול ה-org:
- **כל 38 שדות ה-Lookup/Checkbox קיימים ונראים** (37 היו קיימים ומוסתרים
  ע"י FLS, האחרון נפרס אחרי תיקון package.xml)
- **כל 19 הזרימות פרוסות ופעילות** (8 ולידציות + 11 זרימות פעולה)
- **ערכת sftools אומתה מול org אמיתי** — אפשר לארכב את סקריפטי CREATE_*.py

## ⚡ נדרש מהמשתמש עכשיו (עדכון אחרון)
```bash
git pull origin main
python sf.py all     # יפרוס את 4 זרימות ה-stub החדשות (23 זרימות סה"כ)
python sf.py home    # מחליף את עמוד הבית של האפליקציה
python sf.py seed    # יוצר 19 רשומות דמו
```
להדביק את הפלט. אחרי זה לרענן את הדפדפן (Ctrl+F5) ולראות את עמוד הבית החדש
עם רשימות הבקשות/רישיונות/מסמכים והדמו.

## החלטות שהתקבלו (2026-06-10, באישור המשתמש — "תעשה מה שאתה מבין")
1. **אינטגרציות חיצוניות → stub**: 4 זרימות `Stub_Check_*` שממלאות תשובת דמה
   (כתובת מרשם החברות/מיסים, "נקי" מהמרשם הפלילי). מעבר ל-Named Credential
   אמיתי — רק כשיהיו URL ואישורים של שירות אמיתי.
   לכל stub יש guard נגד לולאת טריגר (תנאי "השדה עדיין ריק" / איפוס כפתור).
2. **התראות מייל → נדחו**: אין נמענים אמיתיים ב-sandbox. כשיוחלט — תבניות מייל
   + emailSimple action ב-Flow.

## על הפרויקט
**המטרה האמיתית: בניית ערכת כלים (sftools) לניהול Salesforce דרך API** —
כך שבפרויקט הבא אפשר יהיה להתחבר ל-org חדש ולעבוד מיד.
MOTSF (מערכת רישיונות יבואן על Sandbox) היא פרויקט הניסוי הראשון של הערכה.
הרשומות והזרימות הספציפיות הן אמצעי — הכלי הוא התוצר.

כל הישויות, השדות והקונפיגורציה נוצרים דרך Salesforce Metadata API ו-REST API
באמצעות Python. הקבצים יורדים על ידי המשתמש למחשב מקומי ושם הוא מריץ אותם.

## ארכיטקטורה

```
sftools/                  ← הערכה הגנרית (רב-פעמית, לכל פרויקט)
  auth.py                 ← JWT Bearer Flow
  client.py               ← SfClient: SOQL / Tooling / Composite / describe
  deploy.py               ← Metadata Deploy ZIP (הדרך שמוכחת כעובדת)
  inventory.py            ← מלאי שדות אמיתי + זיהוי פערי FLS
  fls.py                  ← Permission Sets / ObjectPermissions / FieldPermissions
  generators/fields.py    ← XML לכל סוגי השדות (כולל Lookup/Checkbox)
  generators/flows.py     ← XML לזרימות ולידציה (before_save)
projects/motsf/           ← הגדרות הפרויקט כדאטה (JSON), לא קוד
  project.json            ← ישויות, Permission Set, פרופיל
  fields.json             ← 38 שדות Lookup/Checkbox
  flows_validations.json  ← 8 זרימות ולידציה (before_save + customError)
  flows_actions.json      ← 11 זרימות פעולה (after_save: לוגים + עדכון סטטוס)
sf.py                     ← CLI: inspect / fields / flows / all
```

פרויקט חדש = תיקייה חדשה תחת `projects/` עם שלושה קבצי JSON. אפס קוד חדש.

הסקריפטים הוותיקים (CREATE_*.py) נשארים עד שהערכה תאומת מול ה-org —
נבדק שהיא מייצרת XML זהה בייט-לבייט לסקריפטים המוכחים.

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

### 🔑 תגלית מרכזית — FLS (Field-Level Security)
- שדה שנוצר דרך ה-API (Metadata/Tooling/Deploy) נוצר **ללא FLS לאף פרופיל** —
  גם לא ל-System Administrator (מקור: תיעוד Salesforce + Gearset)
- `describe` של REST **מסתיר** שדות שאין עליהם הרשאת שדה — כלומר שדה יכול
  להתקיים ב-org ולא להופיע ב-INSPECT_FIELDS.py!
- Tooling API (`SELECT DeveloperName FROM CustomField WHERE TableEnumOrId=<DurableId>`)
  מציג את כל השדות **ללא תלות ב-FLS** — זו הדרך לבדוק מה באמת קיים
- הפתרון: הוספת רשומות `FieldPermissions` דרך REST —
  `ParentId` = Permission Set, או ה-Permission Set של פרופיל
  (`IsOwnedByProfile=true AND Profile.Name='System Administrator'`)
- FIX_PERMISSIONS2.py העניק רק ObjectPermissions, אף סקריפט לא העניק FieldPermissions —
  ובנוסף רשימת האובייקטים שלו בשמות הישנים (Permit__c, Document__c)
- שדות חובה (required) ו-Master-Detail לא ניתנים להגדרת FLS — שגיאה צפויה ולא מזיקה

### Deploy API — פרטים טכניים
- Endpoint: `POST /services/Soap/m/60.0`
- תגובה: `<id>` (לא `<asyncProcessId>` — שגוי בדוקומנטציה ישנה)
- סטטוס `Queued` = תקין, צריך לבדוק עם `checkDeployStatus`
- אל תשים `<runTests/>` ב-DeployOptions — שגיאה INVALID_OPERATION
- **פריסת שדות בודדים: ב-package.xml לרשום `CustomField` עם `Obj__c.Field__c`** —
  רישום `CustomObject` עם קובץ .object שמכיל רק שדות נכשל:
  `Must specify a non-empty label for the CustomObject` (אומת בהרצה 2026-06-10)

### לקחים מההרצה האמיתית הראשונה (2026-06-10)
- **תיאוריית ה-FLS אומתה:** 37/38 שדות Lookup/Checkbox היו קיימים ב-org כל הזמן,
  רק מוסתרים. אחרי הענקת FieldPermissions — כולם נראים ב-describe
- שגיאת `bad value for restricted picklist field` בהוספת FieldPermissions =
  השדה אינו ניתן ל-FLS (שדה חובה — תמיד גלוי). צפוי ולא מזיק,
  ה-toolkit מסכם אותם בשורה אחת במקום להציף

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

### CREATE_FIELDS_FINAL.py ⭐ הפתרון המלא ל-Lookup/Checkbox — להריץ!
מקצה לקצה: (1) מלאי אמיתי דרך Tooling API (עוקף FLS), (2) Deploy ZIP של
השדות החסרים, (3) הענקת FieldPermissions לכל השדות — גם ל-MOTSF_Full וגם
לפרופיל System Administrator (+ObjectPermissions בשמות העדכניים),
(4) אימות סופי דרך describe. בטוח להרצה חוזרת.
מחליף את: CREATE_FIELDS_DEPLOY.py, CREATE_FIELDS_TOOLING.py, DEBUG_FIELD.py.

### CREATE_ENTITY.py ⚠️ חלקי
יוצר את כל הישויות (Custom Objects) והשדות ב-Salesforce.
17 ישויות. בטוח להרצה חוזרת.
**בעיה פתוחה:** Lookup ו-Checkbox לא נוצרים דרך mdapi — הפתרון עבר ל-CREATE_FIELDS_FINAL.py.

### CREATE_FIELDS_DEPLOY.py / CREATE_FIELDS_TOOLING.py / DEBUG_FIELD.py 🗄️ הוחלפו
ניסיונות ביניים — הוחלפו על ידי CREATE_FIELDS_FINAL.py (שיוצר גם FLS, בלעדיו
השדות לא נראים גם אם נוצרו).

### CREATE_FLOWS.py ⭐ מחולל ולידציות — כל 8 ה-before_save
יוצר את כל 8 זרימות הולידציה מהאפיון דרך Metadata Deploy API (ZIP).
כולל בדיקה מוקדמת (preflight) ששדות המפתח קיימים, ואימות FlowDefinition דרך Tooling.
**להריץ רק אחרי ש-CREATE_FIELDS_FINAL.py ירוק.**
מחליף את CREATE_FLOWS_VALIDATION.py.

לקחים שמוטמעים בו (פערים בין אפיון הזרימות לסכמה בפועל):
- `importer_type_cd`/`request_type_cd` הם Picklist בעברית — לא קודים מספריים
  (1=יבואן ישיר/רישיון חדש, 2=יבואן עקיף/הוספת תוצר, 3=יבואן זעיר/עדכון סיווגים, 4=חידוש)
- `status_cd` הוא Number
- traversal ב-Flow לפי שם השדה: `RequestId__c` → `RequestId__r` (לא relationshipName!)
- `product_count` יושב על `request_product`, לא על `request` כפי שנכתב באפיון
- אם Deploy של Flow פעיל נכשל: Setup → Process Automation Settings →
  'Deploy processes and flows as active'

### CREATE_FLOWS_VALIDATION.py 🗄️ הוחלף
טיוטה ל-Flow בודד — הוחלף על ידי CREATE_FLOWS.py (שגם מתקן בו שני באגים:
`Request__r` במקום `RequestId__r`, והשוואת Picklist למספר במקום לערך טקסט).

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

## מצב הזרימות: 23 מתוך 32 ממומשות

### ✅ ממומשות (ב-projects/motsf/)
- 8 ולידציות before_save (flows_validations.json)
- 11 זרימות פעולה after_save (flows_actions.json) — דפוס: כפתור → לוגים → עדכון
  סטטוס → איפוס כפתור (האיפוס מונע לולאת טריגר)
- 4 זרימות stub לאינטגרציות (Stub_Check_*) — ממלאות תשובת דמה במקום קריאה חיצונית

### מיפוי call_service → יצירת רשומות (מוטמע ב-flows_actions.json)
| service | רשומה שנוצרת |
|---|---|
| `add_request_status` | RequestLog__c (RequestId, RequestStatusCd, RequestStatusDate) |
| `add_product_status` | RequestProductLog__c |
| `add_document_status` | RequestDocumentLog__c |
| `add_request_approval` | RequestApproval__c (ApprovalCd = ערך Picklist בעברית) |

### ⏸️ 9 זרימות נדחו — וסיבתן
- **3 התראות מייל** (תזכורת השלמה, התראת מסמכים, התראת חידוש) — נדחו
  בהחלטה (אין נמענים אמיתיים ב-sandbox)
- **generate_license_pdf + send_license_to_importer** — הפקת PDF ושליחתו
- **add_required_document_by_*** — סמנטיקה לא ברורה (רשומה יוצרת רשומה זהה?)
- **update_importer_on_license_approval** — מערכת MF חיצונית
- **update_license_product_expiration** — פער סכמה: אין `request_id` על `license_product`
- חלק מהזרימות הממומשות מדלגות על צעד notification — מתועד בשדה `skipped` ב-JSON

## כיוונים פתוחים לסשן הבא
1. **להריץ `python sf.py all`** — שדות + FLS + כל 19 הזרימות, עם אימות בכל שלב
2. **החלטות משתמש לזרימות שנדחו** — stub או Named Credential לאינטגרציות; תבניות מייל
3. **לעדכן את INSPECT_FIELDS.py** — או פשוט להשתמש ב-`python sf.py inspect` (כבר משווה Tooling מול describe)
