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

## שדות שדורשים יצירה עתידית (דרך Flow)
- `ProductsCount__c` על `Request__c` — ספירת מוצרים
- `DocumentsCount__c` על `Request__c` — ספירת מסמכים
- `RequestStatusDate__c` על `Request__c` — תאריך עדכון סטטוס אחרון
