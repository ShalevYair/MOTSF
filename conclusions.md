# מסקנות — MOTSF

## List Views (Metadata API)

### פורמט שמות עמודות
- שדות סטנדרטיים: **uppercase** — `NAME`, `CREATED_DATE`
- Custom fields: **mixed case עם `__c`** — `Status__c`, `CompanyName__c`
- uppercase לא עובד על custom fields: `STATUS__C` → שגיאה
- prefix אובייקט עובד אך מיותר: `Request__c.Status__c` == `Status__c`

### שדות סטנדרטיים שלא נתמכים כעמודת ListView ב-Custom Objects
- `LastModifiedDate` / `LAST_MODIFIED_DATE` — לא עובד על Custom Objects

### פילטרים
- שדה הפילטר גם הוא דורש mixed case: `"field": "Status__c"`

---

## אימות JWT
- `aud` הנכון ל-Sandbox: `https://test.salesforce.com`
- ניתן לנסות גם את ה-My Domain URL כ-fallback

---

## Custom Tabs ו-Lightning App (Metadata API)

### Custom Tabs
- יש ליצור CustomTab לפני שמוסיפים אובייקט לאפליקציה
- הפרמטר הנכון: `customObject=True` (לא `sobjectName`)
- `fullName` של הטאב = שם האובייקט: `Request__c`, `Permit__c`

### CustomApplication
- חייב לכלול: `uiType=Lightning`, `navType=Standard`, `formFactors=["Large"]`
- ללא `uiType=Lightning` — נוצרת Classic app שלא מופיעה ב-App Launcher
- האפליקציה נוצרת דרך Metadata API אבל **לא מוקצית אוטומטית לשום פרופיל**
- `AppDefinition` SOQL מחזיר רק אפליקציות שמוקצות לפרופיל הנוכחי
- `AppMenuItem` SOQL מחזיר הכל (ללא סינון פרופיל) — שימושי לאבחון

### הקצאת פרופיל — לא ניתן דרך API
- Metadata API `Profile.update` נכשל עם שגיאת type attribute
- `AppDefinition` / Tooling API לא חושפים endpoint לעדכון Profile-App visibility
- **הפתרון**: Setup → App Manager → Edit → Navigation Items + User Profiles → ידנית

### טאבי ניווט לא נשמרים אוטומטית
- Navigation Items שנוספו ב-App Builder חייבים Save מפורש
- אם אין כפתור Save — הם כבר שמורים

---

## שדות שדורשים יצירה עתידית (דרך Flow)
- `ProductsCount__c` על `Request__c` — ספירת מוצרים
- `DocumentsCount__c` על `Request__c` — ספירת מסמכים
- `RequestStatusDate__c` על `Request__c` — תאריך עדכון סטטוס אחרון
