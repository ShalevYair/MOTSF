# MOTSF — מערכת ניהול רישיונות יבואן על Salesforce

## על הפרויקט
מערכת, בנויה על גבי Salesforce Sandbox.
כל הישויות, השדות והקונפיגורציה נוצרים דרך Salesforce Metadata API ו-REST API
באמצעות Python + `simple_salesforce`.
הקבצים יורדים על ידי המשתמש למחשב מקומי ושם הוא מריץ אותם. 
המטרה זה ללמוד איך יוצרים ומעדכנים את SALESFORCE באמצעות API.

## אימות
JWT Bearer Flow — קובץ `server.key` + `Agentic.txt` (Base URL, Username, Consumer Key).

## קבצים

### CREATE_ENTITY.py ✅ עובד
יוצר את כל הישויות (Custom Objects) והשדות ב-Salesforce.
17 ישויות: `Importer__c`, `Request__c`, `Permit__c`, `RequestProduct__c` וכו'.
בטוח להרצה חוזרת — מדלג על מה שכבר קיים.

### CREATE_SCREENS.py ⚠️ חלקי
ניסיון ליצור List Views, Reports, Dashboard ו-Lightning App.
- ✅ Dashboard ו-Lightning App נוצרו
- ❌ List Views נכשלו (פורמט עמודות לא ידוע)
- ❌ Reports נכשלו (folder path + ReportType issues)

### CREATE_VIEWS.py ✅ עובד (JSON בלבד)
מייצר `views_config.json` — קונפיגורציה של תצוגות וטפסים לפרונטאנד.
לא יוצר שום דבר ב-Salesforce.
מכיל: 4 תצוגות (רשימות), 2 טפסים (הגשת בקשה, בחינת בקשה).

### CREATE_LAYOUTS.py ❌ ננטש
ניסיון ליצור Page Layouts ב-Salesforce.
נכשל כי:
1. Page Layout לא תומך בשדות מישויות קשורות
2. שמות Related Lists לא מזוהים על ידי Salesforce

### CREATE_LAYOUT_TEST.py ✅ עובד
טסט מינימלי שמוכיח שיצירת Layout בסיסי עובדת (Name + שדה אחד, ללא Related Lists).

### BRINGOBJECTS.py
קובץ עזר לשליפת מידע מ-Salesforce.

## קבצי תוצאה
- `views_config.json` — נוצר על ידי `CREATE_VIEWS.py`

## שדות שדורשים יצירה עתידית ב-Salesforce
- `ProductsCount__c` על `Request__c` — ספירת תוצרים (דרך Flow)
- `DocumentsCount__c` על `Request__c` — ספירת מסמכים (דרך Flow)
- `RequestStatusDate__c` על `Request__c` — תאריך עדכון סטטוס אחרון (דרך Flow)

## כיוונים פתוחים
- List Views — פורמט עמודות נכון עדיין לא נפתר
- טפסים — Page Layouts לא מספיקים; ייתכן שיש צורך ב-LWC
