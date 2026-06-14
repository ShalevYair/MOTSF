# Salesforce — Objects & Fields

## Custom Object — הגדרות

### מידע בסיסי
| שדה | מה זה |
|---|---|
| **Label / Plural Label** | השם שמופיע למשתמש בממשק (לא משפיע על API) |
| **Object Name** | השם הטכני ב-API — `TestObject__c`. לא לשנות אחרי יצירת רשומות |
| **Description** | הערה פנימית, לא מופיעה למשתמשים |

### Record Name
השדה הראשי של כל רשומה (כמו "שם"):
- `Text` — המשתמש מקליד שם חופשי
- `Auto Number` — מספר אוטומטי עולה (`REC-001`, `REC-002`)

### Context-Sensitive Help
לאן המשתמש מגיע כשלוחץ "עזרה" — ברירת מחדל: תיעוד Salesforce הרשמי.

---

## Optional Features
| הגדרה | מה זה |
|---|---|
| **Allow Reports** | מאפשר בניית Reports על האובייקט |
| **Allow Activities** | מאפשר צירוף Tasks ו-Events (פגישות/משימות) לרשומה |
| **Track Field History** | שומר היסטוריה של שינויים בשדות (מי שינה מתי מה) |
| **Allow in Chatter Groups** | שיתוף רשומות ב-Chatter (Slack פנימי של Salesforce) |
| **Enable Licensing** | רלוונטי רק לבניית ISV App למכירה |

---

## Object Classification
| הגדרה | מה זה |
|---|---|
| **Allow Sharing** | מאפשר הגדרת חוקי שיתוף (מי רואה איזו רשומה) |
| **Allow Bulk API Access** | טעינת אלפי רשומות בבת אחת דרך API |
| **Allow Streaming API Access** | האזנה ל-real-time events (כמו WebSocket) |

כשכל 3 מסומנים — האובייקט הוא **Enterprise** (מלא יכולות).

---

## Deployment Status
| אפשרות | מה זה |
|---|---|
| **In Development** | נסתר ממשתמשים רגילים, רק אדמינים רואים |
| **Deployed** | פעיל וזמין לכולם |

---

## Data Types — סוגי שדות

### מיוחדים
| סוג | מה זה |
|---|---|
| **Auto Number** | מספר אוטומטי עולה (`REC-001`, `REC-002`) |
| **Formula** | חישוב אוטומטי מתוך שדות אחרים (read-only) |
| **Roll-Up Summary** | סיכום מ-child records (סכום/מינימום/מקסימום) — רק ב-Master-Detail |

### קשרים בין אובייקטים
| סוג | מה זה |
|---|---|
| **Lookup Relationship** | קישור רופף — אפשר להשאיר ריק |
| **Master-Detail Relationship** | קישור חזק — child לא קיים בלי parent, מחיקת parent מוחק children |
| **External Lookup** | קישור לאובייקט חיצוני מחוץ ל-Salesforce |

### שדות רגילים
| סוג | מה זה |
|---|---|
| **Checkbox** | כן / לא |
| **Currency** | סכום כסף עם פורמט |
| **Date** | תאריך בלבד |
| **Date/Time** | תאריך + שעה |
| **Email** | כתובת מייל עם ולידציה |
| **Geolocation** | קו רוחב + קו אורך |
| **Number** | מספר |
| **Percent** | אחוז |
| **Phone** | מספר טלפון |
| **Picklist** | בחירה מרשימה (dropdown) |
| **Picklist (Multi-Select)** | בחירת כמה ערכים מרשימה |
| **Text** | טקסט חופשי עד 255 תווים |
| **Text Area** | טקסט עם שורות, עד 255 תווים |
| **Text Area (Long)** | עד 131,072 תווים |
| **Text Area (Rich)** | עורך עשיר — bold, תמונות, קישורים |
| **Text (Encrypted)** | טקסט מוצפן לסיסמאות/מידע רגיש |
| **Time** | שעה בלבד |

### מה בוחרים לפי שימוש?
| שימוש | סוג מומלץ |
|---|---|
| שם | Text |
| תאריך | Date |
| סטטוס | Picklist |
| קישור לאובייקט אחר | Lookup Relationship |
| חישוב אוטומטי | Formula |
| מספור אוטומטי | Auto Number |
