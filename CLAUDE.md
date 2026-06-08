# MOTSF — מערכת ניהול רישיונות יבואן על Salesforce

## על הפרויקט
מערכת, בנויה על גבי Salesforce Sandbox.
כל הישויות, השדות והקונפיגורציה נוצרים דרך Salesforce Metadata API ו-REST API
באמצעות Python + `simple_salesforce`.
הקבצים יורדים על ידי המשתמש למחשב מקומי ושם הוא מריץ אותם.
המטרה זה ללמוד איך יוצרים ומעדכנים את SALESFORCE באמצעות API.

## אימות
JWT Bearer Flow — קובץ `server.key` + `Agentic.txt` (Base URL, Username, Consumer Key).
- `aud` הנכון ל-Sandbox: `https://test.salesforce.com`

## קבצים

### CREATE_ENTITY.py ✅ עובד
יוצר את כל הישויות (Custom Objects) והשדות ב-Salesforce.
17 ישויות: `Importer__c`, `Request__c`, `Permit__c`, `RequestProduct__c` וכו'.
בטוח להרצה חוזרת — מדלג על מה שכבר קיים.

### CREATE_LIST_VIEWS.py ✅ עובד
יוצר 4 List Views ב-Salesforce:
- `Request__c.ImportManagerAllRequests` — כל הבקשות
- `Request__c.ImportManagerPendingRequests` — בקשות ממתינות לטיפול
- `Permit__c.ImportManagerAllPermits` — כל הרישיונות
- `Permit__c.ImportManagerActivePermits` — רישיונות פעילים

### CREATE_SAMPLE_DATA.py ✅ עובד
מזריע נתוני דמו לסביבה: 3 יבואנים, 5 בקשות, 5 תוצרי בקשה, 2 רישיונות, 3 תוצרי רישיון.
בטוח להרצה חוזרת. מדפיס קישורים ל-UI בסיום.

### CREATE_APP.py ✅ עובד (חלקי)
יוצר Custom Tabs (בקשות, רישיונות, יבואנים) ו-Lightning App "Import Manager".
- האפליקציה נוצרת ב-Salesforce אך **לא מוקצית אוטומטית לפרופיל**
- כדי לראות אותה ב-App Launcher: Setup → App Manager → Import Manager → Edit → User Profiles → הוסף System Administrator
- Navigation Items (הטאבים) קיימים באפליקציה אך לא נראים בשורת הניווט — בעיה פתוחה

### CREATE_SCREENS.py ⚠️ חלקי
- ✅ Dashboard ו-Lightning App נוצרו (ישן — הוחלף ב-CREATE_APP.py)
- ❌ Reports נכשלו (folder path + ReportType issues) — פתוח

### CREATE_VIEWS.py ✅ עובד (JSON בלבד)
מייצר `views_config.json` — קונפיגורציה של תצוגות וטפסים לפרונטאנד.
לא יוצר שום דבר ב-Salesforce.

### CREATE_LAYOUTS.py ❌ ננטש
נכשל כי Page Layout לא תומך בשדות מישויות קשורות ושמות Related Lists לא מזוהים.

### CREATE_LAYOUT_TEST.py ✅ עובד
טסט מינימלי שמוכיח שיצירת Layout בסיסי עובדת (Name + שדה אחד, ללא Related Lists).

### BRINGOBJECTS.py
קובץ עזר לשליפת רשימת כל האובייקטים מ-Salesforce.

### INSPECT_LIST_VIEW.py
שולף מטדאטה של ListView קיים (לאבחון פורמט עמודות).

### TEST_LIST_VIEW_FORMAT.py
בדק אוטומטית את פורמט שמות עמודות ב-ListView — ראה `conclusions.md`.

### FIND_APP.py
שולף רשימת כל האפליקציות (AppDefinition + AppMenuItem) לאבחון.

### ASSIGN_APP_TO_PROFILE.py
ניסיון לשייך אפליקציה לפרופיל דרך API — נכשל, ראה `conclusions.md`.

## קבצי תוצאה
- `views_config.json` — נוצר על ידי `CREATE_VIEWS.py`
- `conclusions.md` — מסקנות ולקחים מהפיתוח

## פורמט שמות שדות ב-Salesforce API (לקח חשוב)
- שדות סטנדרטיים ב-ListView: **uppercase** — `NAME`, `CREATED_DATE`
- Custom fields בכל מקום: **mixed case עם `__c`** — `Status__c`, `CompanyName__c`
- `LastModifiedDate` לא נתמך כעמודת ListView על Custom Objects
- בעת יצירת רשומות: תמיד לשלוף `describe` קודם ולסנן שדות לא קיימים

## שדות שדורשים יצירה עתידית ב-Salesforce
- `ProductsCount__c` על `Request__c` — ספירת תוצרים (דרך Flow)
- `DocumentsCount__c` על `Request__c` — ספירת מסמכים (דרך Flow)
- `RequestStatusDate__c` על `Request__c` — תאריך עדכון סטטוס אחרון (דרך Flow)

## כיוונים פתוחים
- **טאבי ניווט באפליקציה** — בקשות/רישיונות/יבואנים לא מופיעים בשורת הניווט למרות שהוגדרו
- **Flows** — יצירת 3 Flows לשדות הספירה ותאריך סטטוס
- **Reports** — folder path + ReportType עדיין לא נפתר
- **UI/טפסים** — Page Layouts לא מספיקים; ייתכן שיש צורך ב-LWC
