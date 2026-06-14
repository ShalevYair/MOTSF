# MOTSF — מערכת ניהול רישיונות יבואן על Salesforce

## 📋 אבן דרך (2026-06-11 לילה 2): List Views לפי סטטוס — ממתין לפריסה
- **6 תצוגות מסוננות על Request__c** (טיוטות / בבחינה / השלמות / נדחו /
  אישור מנהל / תשלום) — מפתח `list_views` חדש ב-app_home.json לתצוגות
  עצמאיות שלא מוצגות בעמוד הבית
- המחולל (generators/app.py) תומך עכשיו ב-`filters` (+`booleanFilter`);
  שמות שדות בפילטרים — bare (StatusCd__c), כמו ב-columns
- **תוקן באג רדום**: כמה תצוגות על אותו אובייקט נכתבו כל אחת לקובץ .object
  משלה ודרסו זו את זו — עכשיו מקובצות לקובץ אחד
- פריסה: `python sf.py home` מקומית — ראו NEXT_STEPS.md

## 🛡️ אבן דרך (2026-06-11 לילה): ולידציות־מגן לכפתורים — פרוס ועובד
- תוקן פגם ה-UX: כפתור עם תנאי כניסה שלא מתקיים נחסם עכשיו עם הודעה ברורה
- **8 ולידציות before_save חדשות** ב-flows_validations.json (סה"כ 31 זרימות):
  החזרה להשלמות, דחייה, אישור מנהל תחום/אגף, אישור תשלום, אישור תוצר,
  השלמות תוצר, בדיקת רישום פלילי
- הדפוס: `כפתור IsChanged + EqualTo true + תנאי הכניסה הפוך` → customError;
  ה-`EqualTo true` מונע הפעלת המגן כשזרימת הפעולה מאפסת את הכפתור (true→false)
- נפרס ואומת בממשק (2026-06-11); הערת משתמש: ייתכן פגם תצוגה של ההודעה
  בכרום — לא נחקר, לא חוסם

## ✅ אבן דרך (2026-06-11 ערב): דוחות + דשבורד עובדים!
- `sf.py dashboard` — 3 דוחות Summary + דשבורד "מרכז בקרה" נפרסים ועובדים
- נדרש סימון ידני של Allow Reports על Request__c (כשל שקט של mdapi ביצירה)
- הדשבורד משובץ בעמוד הבית דרך `sf.py home` (רכיב
  desktopDashboards:embeddedDashboard — פוענח עם sf.py retrieve)
- **יכולת חדשה בערכה: `sf.py retrieve Type:Member`** — משיכת מטאדאטה מה-org;
  כך פוענח קידוד רכיב הדשבורד (נחישות-deploy ← קריאת המקור)
- כל הלקחים: "Reports & Dashboards — לקחים" למטה

## ✅ אבן דרך (2026-06-11): כפתור ההגשה עובד! תוקן באג הפיקליסט
- **Submit_Request רץ מקצה לקצה** — 2 לוגים נוצרים, סטטוס מתעדכן, כפתור מתאפס
- שורש הבאג: `RequestStatusCd__c` ו-`RequestProductStatusCd__c` באובייקטי הלוג
  הם **Picklist עם ערכים בעברית** (לא Number!) — ראו לקח חדש למטה
- `sf.py debug-fields` — פקודת אבחון חדשה: טיפוסי שדות + ערכי פיקליסט
- בדיקות שנותרו פתוחות: שרשרת האישורים (4), stubs (5), ולידציות (6) —
  שימו לב לתנאי הכניסה הנוספים (סטטוס/סוג ישות) מעבר לכפתור

## ✅ אבן דרך (2026-06-10): המערכת חיה ועובדת מקצה לקצה
- **כל 38 שדות ה-Lookup/Checkbox קיימים ונראים** + ברירת מחדל 1 לכל StatusCd
- **כל 23 הזרימות פרוסות ופעילות** (8 ולידציות + 11 פעולה + 4 stubs)
- **עמוד בית מותאם** (MOTSF_Home) פעיל באפליקציה, עם טאבים חדשים לישויות
  הנכונות (License__c, RequestDocument__c, LicenseAgent__c) ו-List Views
- **19 רשומות דמו** נוצרו (`sf.py seed`)
- **ערכת sftools אומתה מול org אמיתי** — הסקריפטים הוותיקים הועברו ל-`legacy/`
- **מסכי רשומות מסודרים** ל-6 ישויות, כולל כפתורי תהליך ורשימות קשורות (sf.py layouts)
- צעדים ידניים (חד-פעמיים) מתועדים ב-**MANUAL_STEPS.md**

## ⚡ נדרש מהמשתמש עכשיו
`python sf.py home` מקומית (פריסת 6 ה-List Views לפי סטטוס) + לוודא שהתצוגות
מופיעות בבורר התצוגות של טאב הבקשות — הוראות ב-NEXT_STEPS.md.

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
  retrieve.py             ← Metadata Retrieve ZIP — לראות איך SF מקודד רכיב
  inventory.py            ← מלאי שדות אמיתי + זיהוי פערי FLS
  fls.py                  ← Permission Sets / ObjectPermissions / FieldPermissions
  generators/fields.py    ← XML לכל סוגי השדות (כולל Lookup/Checkbox + defaults)
  generators/flows.py     ← XML לזרימות: ולידציה (before_save) ופעולה (after_save)
  generators/app.py       ← FlexiPage עמוד בית (+דשבורד משובץ), CustomTab,
                            ListView, CustomApplication
  generators/layouts.py   ← Page Layouts
  generators/quickactions.py ← Quick Actions (כפתורי תהליך)
  generators/reports.py   ← Reports + Dashboards (+תיקיות)
  seed.py                 ← רשומות דמו עם aliases ללוקאפים, אידמפוטנטי
projects/motsf/           ← הגדרות הפרויקט כדאטה (JSON), לא קוד
  project.json            ← ישויות, Permission Set, פרופיל
  fields.json             ← 38 שדות Lookup/Checkbox + 7 עדכוני ברירת מחדל
  flows_validations.json  ← 8 זרימות ולידציה (before_save + customError)
  flows_actions.json      ← 15 זרימות פעולה (11 סטטוס/לוגים + 4 stubs)
  app_home.json           ← עמוד הבית (כולל דשבורד משובץ), טאבים, List Views
  dashboard.json          ← 3 דוחות + דשבורד "מרכז בקרה"
  quick_actions.json      ← Quick Actions לכפתורי התהליך
  seed.json               ← 19 רשומות דמו
sf.py                     ← CLI: inspect / fields / flows / home / seed / layouts /
                            actions / dashboard / retrieve / debug-fields / all
```

פרויקט חדש = תיקייה חדשה תחת `projects/` עם קבצי JSON. אפס קוד חדש.
הסקריפטים הוותיקים ב-`legacy/` — הערכה אומתה מולם (XML זהה) ומול ה-org.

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

### לקחים מתיקון כפתור ההגשה (2026-06-11)
- **שדות StatusCd באובייקטי הלוג של הבקשה/תוצר הם Picklist בעברית** —
  `RequestStatusCd__c`: טיוטה/נקלטה/בבחינת גורמי המקצוע/... (9 ערכים, קוד N = ערך N-י);
  `RequestProductStatusCd__c`: בבדיקה/מאושר/... (4 ערכים).
  לעומתם `DocumentStatusCd__c` / `LicenseStatusCd__c` הם Number — חוסר אחידות מהיצירה המקורית
- **Flow ששולח `<numberValue>` לשדה Picklist** — Salesforce זורק את הערך בשקט →
  null → `REQUIRED_FIELD_MISSING`. אין שגיאת deploy! חובה לוודא טיפוס שדה לפני כתיבה
- **שינוי טיפוס שדה (Picklist→Number) דרך Metadata Deploy לא עובד** —
  ה-deploy "מצליח" אבל הטיפוס לא משתנה. עוד כשל שקט של ה-API
- `DataType` אינו שאיל ב-Tooling על CustomField — להשתמש ב-**FieldDefinition**
  (`SELECT QualifiedApiName, DataType FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName='X'`)
- **Windows: `chcp 65001` לפני הרצת sf.py** — אחרת UnicodeEncodeError על אמוג'י (cp1252)
- פגם UX ידוע: כפתור שתנאי הכניסה שלו לא מתקיים (למשל סטטוס לא מתאים) נשאר
  מסומן ולא קורה כלום — אין משוב למשתמש. כיוון לתיקון: ולידציות before_save על הכפתורים

### שמות פרופילים
- REST API מחזיר: `"System Administrator"`
- Metadata API מצפה: `"Admin"` — שם שונה לגמרי!

### Tab Visibility
- `ProfileTabVisibility` ב-Metadata API דורש שהטאב **כבר קיים** לפני העדכון
- `mdapi.Profile.update()` נכשל אם מפנה לטאב שלא נוצר

### Application Visibility
- Lightning App לא מופיע ב-App Launcher ללא `applicationVisibilities` על הפרופיל
- צריך: `visible=True, default=True` ב-Profile metadata

### עמוד בית (FlexiPage) — לקחים מההרצה (2026-06-10)
- תבנית עמוד בית: `home:desktopTemplate` (אזורים top/bottomLeft/bottomRight/sidebar);
  `flexipage:homeTemplateDesktop` לא קיים
- רכיב רשימה: `flexipage:filterListCard` עם `entityName` + `filterName`
  (לא `objectApiName`)
- ישות שנוצרת דרך API לא מקבלת List View בשם All אוטומטית — צריך לפרוס
  `ListView` (member בצורת `Obj.All`, בלוק `listViews` בקובץ ה-.object)
- **שיוך עמוד בית לאפליקציה (actionOverride על standard-home) לא עובר ב-API** —
  `0M0... is not a valid override` — מגבלה ידועה. הפעלה ידנית חד-פעמית
  ב-App Builder (ראו MANUAL_STEPS.md); עדכוני תוכן אחרי ההפעלה כן עוברים ב-API
- טאבים של האפליקציה הצביעו על הישויות הישנות (Permit__c, Document__c) —
  נוצרו טאבים חדשים והוחלפו ב-nav

### Reports & Dashboards — לקחים (2026-06-11)
- **reportType של custom object: `CustomEntity$Request__c`** — לא `Request__c`!
  אחרת `invalid report type` (אומת בהרצה)
- עמודות בדוח על custom object: שדות סטנדרטיים עם קידומת `CUST_`
  (CUST_NAME, CUST_CREATED_DATE), שדות מותאמים בפורמט `Obj__c.Field__c`
  (**נקודה!** `$` בעמודה נותן `no CustomField named X found`; אומת 2026-06-11)
- `showPicturesOnCharts` מותר רק ברכיבי bar אופקיים — להשמיט מכל הרכיבים
- "Allow Reports" לא נקלט ביצירת האובייקטים דרך mdapi (עוד כשל שקט) —
  סומן ידנית ב-Object Manager (Request__c) ב-2026-06-11
- **`HorizontalBarGrouped` לא קיים ב-DashboardComponentType** — הגרף האופקי הוא
  `Bar`; חוקיים: Bar/Column/Line (+Grouped/Stacked), Donut, Pie, Metric, Funnel
- תיקיות נפרסות כ-member של Report/Dashboard עם קובץ `<Folder>-meta.xml` —
  אין טיפוס ReportFolder/DashboardFolder ב-package.xml
- pre-flight ב-`sf.py dashboard`: `GET /analytics/reportTypes` מאמת שה-report
  types קיימים לפני deploy — אם חסר (Reports לא מאופשר על הישות) עוצרים
  עם הסבר במקום להיכשל בלולאה
- בדוח Summary שדה הקיבוץ אסור שיופיע גם כעמודה; רכיב Metric בדשבורד
  חייב indicatorLow/Middle/HighColor
- **שיבוץ דשבורד Lightning בעמוד בית**: הרכיב האמיתי הוא
  `desktopDashboards:embeddedDashboard` עם `dashboardName` (DeveloperName) —
  התגלה רק דרך `sf.py retrieve` של עמוד שנשמר ידנית ב-App Builder.
  `wave:waveDashboard` = CRM Analytics בלבד ("not a valid dashboard devName").
  מוטמע במחולל — `sf.py home` פורס את הדשבורד בעצמו

### Page Layouts — לקחים (2026-06-11, sf.py layouts עובד!)
- שדה חדש מה-API לא מתווסף ל-Layout אוטומטית (כמו FLS) — חובה לפרוס Layout
- שדה Name חייב behavior=Required (לא Edit)
- related list של ישות-בת: פורמט Child__c.Field__c (לא relationshipName__r)
- שם ה-Layout הקיים יכול להיות בעברית — מזהים דרך Tooling: SELECT Name FROM Layout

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

## מצב שדות: ✅ הכל קיים ונראה
כל 38 שדות ה-Lookup/Checkbox + כל שדות הבסיס קיימים עם FLS מלא.
לכל שדות StatusCd__c ברירת מחדל 1. בדיקה: `python sf.py inspect`.

---

## קבצים

### sf.py + sftools/ + projects/motsf/ ⭐ הכלי הראשי — הכל עובר דרכו
`python sf.py inspect|fields|flows|home|seed|layouts|actions|dashboard|retrieve|debug-fields|all`.
`retrieve Type:Member` (למשל `FlexiPage:MOTSF_Home`, תומך `"Flow:*"`) — משיכת
מטאדאטה ל-`retrieved/`; רכיב בודד מודפס גם למסך. זה הכלי לפענוח קידוד של
רכיבים שהוספו ידנית (במקום לנחש מול שגיאות deploy).

### legacy/ 🗄️ הסקריפטים הוותיקים (CREATE_*, FIX_*, INSPECT_*, DIAGNOSE...)
הועברו לארכיון אחרי שהערכה אומתה מול ה-org (2026-06-10).
עדיין רצים משם במקרה הצורך (מחפשים את Agentic.txt גם בתיקיית האב).
הידע שבהם הוטמע ב-sftools; הלקחים מתועדים כאן למעלה.

### MANUAL_STEPS.md 📌 הצעדים הידניים
מה שלא עובר ב-API: Connected App ראשוני, הפעלת עמוד הבית ב-App Builder
(בוצע), Allow Reports על ישות (בוצע ל-Request__c), ובעתיד — Named
Credentials ותבניות מייל.

---

## אפיון עבודה (Flows)
קובץ: `אפיון טכני לרישיון יבואן - זרימות עבודה.csv`
35 זרימות עבודה על 5 ישויות.
**סטטוס:** 23 ממומשות, 9 נדחו — ראו "מצב הזרימות" למטה.

---

## מצב הזרימות: 23 מתוך 32 זרימות האפיון ממומשות (+8 ולידציות־מגן = 31 קבצי Flow)

### ✅ ממומשות (ב-projects/motsf/)
- 8 ולידציות before_save (flows_validations.json)
- 8 ולידציות־מגן לכפתורים (flows_validations.json, Validate_Button_* +
  Validate_Payment_Confirmation_Status) — לא חלק מ-35 זרימות האפיון; תיקון UX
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
1. **בדיקות פונקציונליות של הזרימות** — שרשרת האישורים, stubs, ולידציות
   (תנאי כניסה: סטטוס/סוג ישות מעבר לכפתור) — ראו אבן דרך 2026-06-11
2. ~~תיקון פגם UX בכפתורים~~ ✅ מומש 2026-06-11 (8 ולידציות־מגן; ממתין לפריסה — NEXT_STEPS.md)
3. ~~List Views לפי סטטוס~~ ✅ מומש 2026-06-11 (6 תצוגות; ממתין לפריסה — `sf.py home`)
4. **Quick Actions — בדיקה ומעקב** — `python sf.py actions` → רענן ובדוק שהכפתורים מופיעים ועובדים
5. **9 הזרימות שנדחו** — PDF, מיילים, מערכת MF (ראו "זרימות נדחו" למעלה)
6. **המבחן הגדול של הערכה: פרויקט שני נקי** תחת `projects/` — JSON בלבד, אפס
   קוד חדש; יחשוף איפה הערכה עדיין תפורה על MOTSF. ובהמשך: טריטוריות API
   חדשות (Apex דרך Tooling, Named Credentials, הרצת דוחות ב-REST)
~~דוחות ולוח מחוונים~~ ✅ הושלם 2026-06-11 (`sf.py dashboard`)
