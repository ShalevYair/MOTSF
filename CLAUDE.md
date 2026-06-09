# MOTSF — מערכת ניהול רישיונות יבואן על Salesforce

## על הפרויקט
מערכת, בנויה על גבי Salesforce Sandbox.
כל הישויות, השדות והקונפיגורציה נוצרים דרך Salesforce Metadata API ו-REST API
באמצעות Python + `simple_salesforce`.
הקבצים יורדים על ידי המשתמש למחשב מקומי ושם הוא מריץ אותם.
המטרה זה ללמוד איך יוצרים ומעדכנים את SALESFORCE באמצעות API.

## אימות
JWT Bearer Flow — קובץ `server.key` + `Agentic.txt` (Base URL, Username, Consumer Key).
FOLDER fallback: `Path(__file__).parent` → אם לא קיים שם, `FOLDER = FOLDER.parent` (כלומר C:\PY\)

---

## הבעיה המרכזית — "Zombie Fields" 🧟

### מה זה zombie field
שדה שנוצר דרך `mdapi.CustomField.create()` (createMetadata SOAP) —
קיים ב-Tooling API / Metadata Retrieve XML
אבל **לא** מופיע ב-`describe` ולא נגיש ב-SOQL.
Salesforce יצר רשומת metadata אבל **לא הקצה עמודה פיזית בסכמה**.

### מה אומרים הנתונים (מאומת)
| בדיקה | תוצאה |
|---|---|
| Tooling API `CustomField` WHERE EntityDefinition | **60 שדות** ל-Request__c |
| REST `describe` | **12 שדות** בלבד |
| SOQL על zombie field | **INVALID_FIELD** |
| Tooling API DELETE | 400 `insufficient access` — לא עובד |
| `destructiveChanges.xml` SOAP Deploy | **מוחק בהצלחה** ✅ |

### 12 שדות פעילים על Request__c (נוצרו ראשונים, יש להם עמודה)
`StatusCd__c`, `CompanyName__c`, `CompanyIdentificationNumber__c`, `ApplicantFirstName__c`,
`ApplicantLastName__c`, `ApplicantIdentificationNumber__c`, `ApplicantEmail__c`,
`ApplicantPhoneNumber__c`, `ImporterTypeCd__c`, `ImporterEntityCd__c`,
`RequestTypeCd__c`, `Status__c`

### 24 zombie fields על Request__c (ידועים, אומתו ב-DEBUG_FIELD.py)
`AllDocumentsApproved__c`, `AllProductsApproved__c`, `ApproveRequestButtonDepartmentManager__c`,
`ApproveRequestButtonImportManager__c`, `CheckCriminalRecordButton__c`, `CompanyAddress__c`,
`CriminalRecordStatus__c`, `DocumentsCount__c`, `GeneralRemark__c`, `GeneratePdfPreviewButton__c`,
`InternalRemark__c`, `LicenseDocumentPath__c`, `LicenseId__c`, `NewExpirationDate__c`,
`PaymentStatus__c`, `PermitId__c` (ישן), `ProductsCount__c`, `RejectRequestButton__c`,
`RequestStatusDate__c`, `RequiredDocumentsAttachedCount__c`, `RequiredDocumentsTotalCount__c`,
`SendForCompletionButton__c`, `SendLicenseButton__c`, `SubmitButton__c`

### ישויות אחרות — zombie על כל ה-Lookup/Checkbox (נוצרו באותו גל)
כל שדות Lookup ו-Checkbox על כל הישויות (RequestProduct, License, וכו')
נוצרו באותו גל בעייתי ← צפויים גם הם להיות zombies.

---

## תוכנית הפתרון

### שלב 0 (אבחון) — הרץ TEST_NEW_FIELD.py
יוצר שדה חדש לגמרי דרך Tooling API ובודק אם מופיע ב-describe.
- ✅ מופיע → הבעיה ספציפית לזומבים → המשך לשלב 1
- ❌ לא מופיע → בעיה עמוקה (הרשאות Connected App) → בדוק scope = `api, full`

### שלב 1 — הרץ FIX_ZOMBIE_FIELDS.py עם TEST_MODE=True
מוחק רק AllProductsApproved__c ופורוס מחדש → בודק אם הפתרון עובד על שדה בודד.

### שלב 2 — הרץ FIX_ZOMBIE_FIELDS.py עם TEST_MODE=False
מוחק את **כל** ה-zombies בכל הישויות ופורוס מחדש את כולם.

### שלב 3 — אמת עם INSPECT_FIELDS.py
וודא שכל השדות מופיעים ב-describe.

### שלב 4 — הרץ CREATE_FLOWS_VALIDATION.py
עכשיו שה-Lookup fields קיימים, אפשר לבנות את ה-Flows.

---

## לקחים טכניים חשובים

### `mdapi.CustomField.create()` יוצר zombie fields
- לא נכשל — **מצליח** ליצור metadata record
- אבל לא מקצה עמודת סכמה → zombie
- **לא להשתמש ביצירת שדות חדשים**

### גישה נכונה לפריסת שדות
- **SOAP Metadata Deploy עם ZIP** (CustomObject type, קבצי .object)
- לאחר מחיקת zombies, Deploy רגיל יצור שדות אמיתיים

### destructiveChanges.xml — מחיקת שדות
```
ZIP:
  destructiveChanges.xml  ← רשימת שדות למחיקה (type=CustomField)
  package.xml             ← ריק (version בלבד)
```
- עובד! ✅ אפשר למחוק שדות zombie
- `purgeOnDelete=true` חשוב לסיום מהיר

### package.xml — שמות סוגים
- לפריסת שדות: `<name>CustomObject</name>` + קבצי `.object`
- למחיקת שדות: `<name>CustomField</name>` + `Obj__c.Field__c` ב-members

### שגיאות ידועות
| שגיאה | סיבה | פתרון |
|---|---|---|
| `Cannot update referenceTo` | Lookup קיים ומצביע לאובייקט אחר | מחק ובנה מחדש |
| DELETE Tooling API 400 | `insufficient access` | השתמש ב-destructiveChanges.xml |
| `DUPLICATE_DEVELOPER_NAME` | zombie קיים | מחק אותו קודם |

### שמות פרופילים
- REST API: `"System Administrator"`
- Metadata API מצפה: `"Admin"` — שם שונה!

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

---

## מצב שדות ב-Salesforce (נכון לסשן הנוכחי)

### ✅ שדות פעילים ב-describe
- `Request__c`: 12 שדות (ראה למעלה)
- `License__c`: 11 שדות (ישות חדשה, נוצרה מלאה)
- `LicenseProduct__c`: ExpirationDate__c, ManufacturerName__c, ProductCd__c, StatusCd__c
- `RequestDocument__c`: DocumentCd__c, RequireTypeCd__c, StatusCd__c

### 🧟 שדות zombie
- `Request__c`: 24 שדות ידועים (ראה רשימה למעלה)
- שאר הישויות: כל Lookup/Checkbox (לא אומתו אחד אחד)

---

## קבצים

### TEST_NEW_FIELD.py 🔬 אבחון
יוצר שדה Checkbox חדש דרך Tooling API ובודק אם מופיע ב-describe.
**הרץ ראשון** לפני FIX_ZOMBIE_FIELDS.

### FIX_ZOMBIE_FIELDS.py 🔧 כלי מחיקה ופריסה
`TEST_MODE = True` → בודק רק AllProductsApproved__c.
`TEST_MODE = False` → מוחק ופורוס מחדש את כל ה-zombies.
**שני שלבים:** destructiveChanges deploy → SOAP redeploy.

### CREATE_ENTITY.py ⚠️ חלקי
יוצר ישויות ושדות. יצר zombie fields לכל Lookup/Checkbox.
**לא להריץ מחדש** — יחזיר "already_exists" לכולם.

### CREATE_FIELDS_DEPLOY.py 📦 פריסת Lookup/Checkbox
פורוס שדות Lookup ו-Checkbox דרך SOAP Deploy.
**הרץ לאחר** שFIX_ZOMBIE_FIELDS ניקה את המקום.

### INSPECT_FIELDS.py ✅ כלי אבחון
שולף שמות ושדות מ-Salesforce. בדוק אחרי FIX_ZOMBIE_FIELDS.

### DEBUG_FIELD.py ✅ כלי אבחון
מראה raw Tooling API response לשדה ספציפי.

### CREATE_FLOWS_VALIDATION.py ⏳ טיוטה
ממתין לכך שה-Lookup fields יקומו.

### CREATE_TABS_DEPLOY.py ✅ עובד
יוצר Custom Tabs ו-Lightning App.

### FIX_APP_VISIBILITY.py ✅ עובד
משייך Lightning App לפרופיל Admin + Permission Set.

---

## אפיון עבודה (Flows)
35 זרימות עבודה על 5 ישויות.
קובץ: `אפיון טכני לרישיון יבואן - זרימות עבודה.csv`
**סטטוס:** ממתין להשלמת שדות.
