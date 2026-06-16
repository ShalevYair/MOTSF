# LESSONS.md — לקחים טכניים על Salesforce API

ידע יציב שנצבר מהרצות אמיתיות. רלוונטי לכל פרויקט sftools.

---

## sftools — מוסכמות JSON לפרויקטים

- **Picklist**: `"picklist_values"` **או** `"values"` — שניהם תקינים (הגנרטור תומך בשניהם)
- **Lookup**: `"relationship_name"` אופציונלי — אם חסר, נגזר אוטומטית: `FieldName` ← `FieldNamer`
- **`debug_objects`** ב-project.json — רשימת אובייקטים ל-`sf.py debug-fields` (ברירת מחדל: כל `objects`)
- **`smoke_tests`** ב-project.json — תרחישי בדיקת end-to-end ל-`sf.py test`

---

## Metadata Deploy API (ZIP/SOAP) — העיקרון הבסיסי

**זו הדרך היחידה שעובדת** ל: CustomField (Lookup/Checkbox), CustomTab, CustomApplication, Flow.
`simple_salesforce.mdapi` נכשל בשקט על חלקם — לא להשתמש בו ליצירה.

- Endpoint: `POST /services/Soap/m/60.0`
- תגובה: `<id>` (לא `<asyncProcessId>` — שגוי בדוקומנטציה ישנה)
- סטטוס `Queued` = תקין, ממשיכים ל-`checkDeployStatus`
- אסור `<runTests/>` ב-DeployOptions — שגיאה `INVALID_OPERATION`
- פריסת שדות בודדים: ב-package.xml לרשום `CustomField` עם `Obj__c.Field__c` (לא `CustomObject`)
- **יצירת אובייקט מותאם:** `sf.py objects` פורס `CustomObject` חדש דרך MDAPI.
  פורמט ה-ZIP: `objects/Obj__c.object` (עם `__c`, בלי תת-תיקייה ובלי `-meta.xml`),
  ושם החבר ב-package.xml **כולל** `__c`. תוויות מ-`object_labels` ב-project.json.
  הצעד רץ ראשון ב-`setup` (לפני fields), מדלג על אובייקטים שכבר קיימים ב-org

### כשלים שקטים ידועים של SF Metadata API

| פעולה | מה קורה |
|---|---|
| `mdapi.CustomTab.create()` | לא יוצר כלום — כשל שקט |
| `mdapi.CustomField.create()` עם Lookup/Checkbox | לא יוצר כלום — כשל שקט |
| שינוי טיפוס שדה דרך Deploy | "מצליח" אבל הטיפוס לא משתנה |
| Allow Reports על ישות דרך mdapi | לא נקלט — צריך ידנית |
| Flow ששולח `numberValue` לשדה Picklist | הערך נזרק בשקט → null → REQUIRED_FIELD_MISSING |

---

## FLS (Field-Level Security) — תגלית מרכזית

- שדה שנוצר דרך ה-API (כל דרך) נוצר **ללא FLS לאף פרופיל** — גם לא ל-System Administrator
- `describe` של REST **מסתיר** שדות ללא FLS — שדה יכול להתקיים ולא להופיע
- **Tooling API עוקף FLS**: `SELECT DeveloperName FROM CustomField WHERE TableEnumOrId=<DurableId>`
  - **semi-join לא נתמך ב-Tooling** — `WHERE TableEnumOrId IN (SELECT DurableId FROM EntityDefinition ...)`
    מחזיר 400. חובה שתי שאילתות: קודם `DurableId` מ-`EntityDefinition`, ואז שאילתה שנייה.
    (תוקן ב-`warn_silent_failures` — היה מפיל את בדיקת הכשלים השקטים אחרי כל deploy)
- הפתרון: הוספת `FieldPermissions` דרך REST על Permission Set של הפרופיל
  (`IsOwnedByProfile=true AND Profile.Name='System Administrator'`)
- שדות חובה (required) ו-Master-Detail לא ניתנים ל-FLS — שגיאה צפויה ולא מזיקה

---

## Flows

- אלמנטים בקובץ Flow חייבים בסדר **אלפביתי** (כמו sfdx retrieve)
- Picklist — תמיד `stringValue` (ערך הטקסט), לא קוד מספרי
- `conditionLogic` תומך ב-`"and"` / `"or"` / ביטוי כמו `"1 AND (2 OR 3)"`
- Lookup traversal: `RequestId__c → RequestId__r` (לא relationshipName מותאם)
- Deploy Flow פעיל נכשל? → Setup → Process Automation Settings → "Deploy processes and flows as active"

---

## FlexiPage (עמוד בית)

- תבנית: `home:desktopTemplate` עם אזורים `top/bottomLeft/bottomRight/sidebar`
  (`flexipage:homeTemplateDesktop` לא קיים)
- רכיב רשימה: `flexipage:filterListCard` עם `entityName` + `filterName` (לא `objectApiName`)
- ישות שנוצרת דרך API לא מקבלת List View "All" אוטומטית — חייבים לפרוס `ListView`
- **שיוך עמוד בית לאפליקציה (actionOverride על standard-home) לא עובר ב-API** —
  מגבלה ידועה. הפעלה ידנית חד-פעמית ב-App Builder; עדכוני תוכן אחרי ההפעלה כן עוברים
- **קריטי לאפליקציה חדשה:** אסור לפרוס את ה-`CustomApplication` *יחד* עם ה-actionOverride —
  כשל ה-override מגלגל אחורה את כל ה-deploy והאפליקציה כלל לא נוצרת. `sf.py home`
  פורס את האפליקציה בלי ה-override (`application_xml(..., with_home_override=False)`),
  ושיוך עמוד הבית נשאר ידני
- **CustomApplication חדשה אינה גלויה לאף פרופיל אוטומטית** — לא תופיע ב-App Launcher
  עד שמשייכים ידנית: App Manager → Edit → User Profiles (או Profile → Custom App Settings)
- דשבורד בעמוד בית: `desktopDashboards:embeddedDashboard` עם `dashboardName` (DeveloperName)
  (`wave:waveDashboard` = CRM Analytics בלבד)

---

## Reports & Dashboards

- reportType של custom object: `CustomEntity$Obj__c` (לא `Obj__c`)
- עמודות על custom object: שדות סטנדרטיים עם קידומת `CUST_` (CUST_NAME, CUST_CREATED_DATE)
  שדות מותאמים: `Obj__c.Field__c` (**נקודה**, לא `$`)
- `HorizontalBarGrouped` לא קיים — הגרף האופקי הוא `Bar`
  חוקיים: Bar/Column/Line (+Grouped/Stacked), Donut, Pie, Metric, Funnel
- תיקיות: member של Report/Dashboard עם `<Folder>-meta.xml` — אין טיפוס ReportFolder ב-package.xml
- בדוח Summary: שדה קיבוץ אסור שיופיע גם כעמודה
- Metric בדשבורד: חייב `indicatorLow/Middle/HighColor`

---

## Page Layouts

- שדה חדש מה-API לא מתווסף ל-Layout אוטומטית — חובה לפרוס Layout
- שדה Name חייב `behavior=Required` (לא `Edit`)
- related list: פורמט `Child__c.Field__c` (לא `relationshipName__r`)
- שם ה-Layout הקיים יכול להיות בעברית — מאתרים דרך Tooling: `SELECT Name FROM Layout`

---

## שמות ופרופילים

- REST API מחזיר שם פרופיל: `"System Administrator"`
- Metadata API מצפה: `"Admin"` — שם שונה!
- `ProfileTabVisibility` ב-Metadata API דורש שהטאב **כבר קיים**
- Lightning App לא מופיע ב-App Launcher ללא `applicationVisibilities` על הפרופיל

---

## שונות

- **Windows**: `chcp 65001` לפני הרצת sf.py — אחרת UnicodeEncodeError על אמוג'י (cp1252)
- `DataType` אינו שאיל ב-Tooling על CustomField — להשתמש ב-`FieldDefinition`:
  `SELECT QualifiedApiName, DataType FROM FieldDefinition WHERE EntityDefinition.QualifiedApiName='X'`
- `sf.py retrieve Type:Member` — הדרך לפענח קידוד של רכיבים שנשמרו ידנית ב-UI
