# MOTSF — מערכת ניהול רישיונות יבואן על Salesforce

## על הפרויקט
מערכת, בנויה על גבי Salesforce Sandbox.
כל הישויות, השדות והקונפיגורציה נוצרים דרך Salesforce Metadata API ו-REST API
באמצעות Python + `simple_salesforce`.
הקבצים יורדים על ידי המשתמש למחשב מקומי ושם הוא מריץ אותם. 
המטרה זה ללמוד איך יוצרים ומעדכנים את SALESFORCE באמצעות API.

## אימות
JWT Bearer Flow — קובץ `server.key` + `Agentic.txt` (Base URL, Username, Consumer Key).

## לקחים טכניים חשובים

### `simple_salesforce` mdapi — לא עובד ל-CustomTab / CustomApplication
- `mdapi.CustomTab.create()` נכשל בשקט — לא יוצר כלום
- `mdapi.CustomApplication.update()` לא עדכן navItems (AppMenuItemType לא קיים)
- הפתרון: **Metadata Deploy API עם ZIP** (SOAP) — זו הדרך היחידה שעובדת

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

## קבצים

### CREATE_ENTITY.py ✅ עובד
יוצר את כל הישויות (Custom Objects) והשדות ב-Salesforce.
17 ישויות: `Importer__c`, `Request__c`, `Permit__c`, `RequestProduct__c` וכו'.
בטוח להרצה חוזרת — מדלג על מה שכבר קיים.

### CREATE_SCREENS.py ⚠️ חלקי
ניסיון ליצור List Views, Reports, Dashboard ו-Lightning App.
- ✅ Dashboard ו-Lightning App נוצרו (אבל App לא מופיע ב-App Launcher ללא Profile visibility)
- ❌ List Views נכשלו (פורמט עמודות לא ידוע)
- ❌ Reports נכשלו (folder path + ReportType issues)

### CREATE_TABS_DEPLOY.py ⏳ בבדיקה
יוצר Custom Tabs ו-Lightning App דרך **Metadata Deploy API עם ZIP**.
זו הדרך הנכונה — `mdapi.create()` לא יוצר טאבים בפועל.
Deploy מחזיר `<id>` (לא asyncProcessId) וסטטוס Queued = תקין.

### FIX_APP_VISIBILITY.py ✅ עובד
- משייך Lightning App לפרופיל Admin (`applicationVisibilities`)
- יוצר ומשייך Permission Set MOTSF_Full למשתמש
- נועל ניווט אישי (`isNavPersonalizationDisabled=True`)

### DIAGNOSE.py ✅ כלי אבחון
בודק: פרופיל משתמש, Permission Sets, הרשאות אובייקטים, Custom Tabs קיימים, App קיים.
לשימוש לאיתור בעיות.

### CREATE_TABS.py ❌ לא עובד
ניסיון ליצור Custom Tabs דרך `mdapi.CustomTab.create()` — נכשל בשקט.
הוחלף על ידי CREATE_TABS_DEPLOY.py.

### CREATE_VIEWS.py ✅ עובד (JSON בלבד)
מייצר `views_config.json` — קונפיגורציה של תצוגות וטפסים לפרונטאנד.
לא יוצר שום דבר ב-Salesforce.

### CREATE_LAYOUTS.py ❌ ננטש
נכשל כי Page Layout לא תומך בשדות מישויות קשורות ו-Related Lists.

### CREATE_LAYOUT_TEST.py ✅ עובד
טסט מינימלי — Layout בסיסי (Name + שדה אחד, ללא Related Lists).

### BRINGOBJECTS.py
קובץ עזר לשליפת מידע מ-Salesforce.

## קבצי תוצאה
- `views_config.json` — נוצר על ידי `CREATE_VIEWS.py`

## שדות שדורשים יצירה עתידית ב-Salesforce
- `ProductsCount__c` על `Request__c` — ספירת תוצרים (דרך Flow)
- `DocumentsCount__c` על `Request__c` — ספירת מסמכים (דרך Flow)
- `RequestStatusDate__c` על `Request__c` — תאריך עדכון סטטוס אחרון (דרך Flow)

## כיוונים פתוחים
- Custom Tabs — בבדיקה דרך Deploy API (CREATE_TABS_DEPLOY.py)
- List Views — פורמט עמודות נכון עדיין לא נפתר
- טפסים — Page Layouts לא מספיקים; ייתכן שיש צורך ב-LWC
