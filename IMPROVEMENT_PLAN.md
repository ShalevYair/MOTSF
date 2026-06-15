# תוכנית שיפור sftools

**מטרה:** להפוך את sftools מ"ערכה שעובדת על MOTSF" ל"ערכה גנרית שניתן להרכיב עליה כל פרויקט Salesforce".

**עדכון אחרון:** 2026-06-14  
**סטטוס כללי:** 🟢 שלב 1 הושלם

---

## רקע — מה גילתה הצלילה

### תפירה קריטית שמונעת פרויקט שני
1. **`sf.py` שורות 382–385**: `cmd_debug_fields` מכיל רשימת אובייקטי לוג קשיחה (`RequestLog__c`, `LicenseStatusLog__c` וכו') — לא מגיעה מ-project.json
2. **`generators/flows.py` שורה 89**: שם האלמנט `Check_Conditions` ו-`Conditions_Met` קשיח — לא מונע כלום, אבל מחייב מבנה אחיד
3. **`generators/app.py`**: regions קשיחות (`top/bottomLeft/bottomRight/sidebar`) ו-template קשיח (`home:desktopTemplate`) — כל עמוד בית חייב להיות זהה בפריסה
4. **`--project` flag**: קיים ב-argparse אבל `debug-fields` מתעלם ממנו לחלוטין

### תפירה קלה (לא חוסמת)
- locationX/Y ב-flows.py קשיחים (176, 288...) — ה-Canvas מכוון אוטומטית ב-SF, לא מזיק
- שמות labels בעברית בתוך הגנרטורים (ניתן לפרמטריזציה)
- API version 60.0 קשיחה (ניתן להוסיף כ-config)

### מה גנרי ועובד מצוין
- `deploy.py`, `client.py`, `auth.py`, `fls.py`, `inventory.py` — אפס תפירה
- generators/fields, layouts, quickactions, reports — קולטים input כללי
- pattern ה-JSON (project-as-data) — עובד

---

## שלב 0: פרויקט שני — מבחן העשן
> **מטרה:** לגלות *כל* נקודת תפירה שנפספסה לפני שמתקנים — "היכן נשבר?"

### 0.1 — צור `projects/demo/` עם מינימום
- [x] `project.json` — 2 אובייקטים: `Widget__c`, `WidgetLog__c`
- [x] `fields.json` — Picklist, Checkbox, LongTextArea, Lookup, DateTime
- [x] `flows_validations.json` — ולידציה אחת
- [x] `flows_actions.json` — פעולה אחת (כולל creates + updates)
- [x] `app_home.json` — עמוד בית + טאב
- [x] `seed.json` — 2 רשומות דמו

### 0.2 — dry-run (ללא org)
- [x] הגנרטורים הורצו מקומית — גולו ותוקנו 2 באגים (ראו ממצאים למטה)

### ממצאי מבחן עשן (dry-run, 2026-06-14):

**2 באגים שגולו ותוקנו:**

1. **`fields.py` שורה 83**: Picklist דורש `"picklist_values"` — מפתח לא אינטואיטיבי.
   תיקון: `spec.get("picklist_values") or spec.get("values", [])` — שניהם עובדים.

2. **`fields.py` שורה 46**: Lookup דורש `"relationship_name"` — שדה חובה בלתי מתועד.
   תיקון: ברירת מחדל אוטומטית: `name.replace("__c","").replace("Id","") + "r"`.

**תוצאה אחרי תיקונים:** כל הגנרטורים (fields, flows, home) עברו על `projects/demo` ✅

---

## שלב 1: תיקוני תפירה קריטיים
> **מטרה:** שפרויקט שני יפעל `sf.py --project projects/demo [cmd]` ללא כתיבת קוד

### 1.1 — `cmd_debug_fields` גנרי (sf.py שורות 382–392)
**הבעיה:** רשימת אובייקטי לוג קשיחה:
```python
log_objects = [
    "RequestLog__c", "RequestProductLog__c", ...
]
```
**התיקון:** להוסיף `"debug_objects"` ל-project.json, ו-`cmd_debug_fields` יקרא משם.
```json
// project.json
{
  "debug_objects": ["Widget__c", "WidgetLog__c"]
}
```
- [x] עדכן project.json של motsf עם `debug_objects`
- [x] עדכן `cmd_debug_fields` לקרוא `project.get("debug_objects", project["objects"])`

**קובץ:** `sf.py` שורות 380–392  
**סטטוס:** ✅ הושלם 2026-06-14

---

### 1.2 — `generators/app.py` פרמטרי יותר
**הבעיה:** `home:desktopTemplate` ו-regions קשיחים — כל פרויקט חייב פריסה זהה.
**התיקון:** להוסיף שדה `"template"` ו-`"regions"` ל-`app_home.json` עם ברירות מחדל.
```json
// app_home.json
{
  "flexipage": {
    "template": "home:desktopTemplate",
    "regions": ["top", "bottomLeft", "bottomRight", "sidebar"],
    ...
  }
}
```
- [x] הוסף `template` + `regions` ל-app.py עם ברירות מחדל (`home:desktopTemplate`, `[top, bottomLeft, bottomRight, sidebar]`)
- [x] app_home.json של motsf ממשיך לעבוד ללא שינוי (ברירות מחדל)

**קובץ:** `sftools/generators/app.py`  
**סטטוס:** ✅ הושלם 2026-06-14

---

### 1.3 — אימות post-deploy (detect silent failures)
**הבעיה:** כשלים שקטים של Salesforce — `deploy` מחזיר "הצלחה" אבל שדה/flow לא קיים.  
כרגע יש אימות רק ב-`cmd_fields` (שלב 4) ו-`verify_flows`. אין אימות מקיף.

**התיקון:** פונקציית `verify_deploy(client, types_members_dict)` ב-`sftools/deploy.py` שאחרי כל deploy:
- לשדות: `real_fields()` ומוודאת שכל שדה קיים
- ל-flows: `FlowDefinition` דרך Tooling
- מחזירה רשימת מה חסר, מדפיסה `⚠️ WARNING: silent failure detected`

- [x] כתב `warn_silent_failures()` ב-`sftools/deploy.py` — תומך ב-Flow וב-CustomField
- [x] חובר אוטומטית אחרי `deploy_and_wait` ב-`cmd_fields` ו-`cmd_flows`

**קובץ:** `sftools/deploy.py`, `sf.py`  
**סטטוס:** ✅ הושלם 2026-06-14

---

## שלב 2: שיפורים לאיכות הערכה
> **מטרה:** להפוך שגיאות נפוצות לחוויה טובה יותר

### 2.1 — `sf.py test` — בדיקת end-to-end לפרויקט
**הבעיה:** 31 זרימות נבדקות ידנית בלבד. אין רגרסיה אוטומטית.
**התיקון:** פקודה חדשה `sf.py test` שמריצה תרחיש:
1. מוצאת רשומת `seed` קיימת (לפי alias מ-seed.json)
2. מעדכנת שדה-כפתור → `true`
3. מחכה (polling) לעדכון סטטוס
4. בודקת שנוצרו לוגים
5. מאפסת הרשומה

> הדפוס ה-JSON ב-`project.json`:
```json
"smoke_tests": [
  {
    "name": "submit_request_flow",
    "record_seed_alias": "req_demo",
    "trigger_field": "SubmitButton__c",
    "expect_status_field": "StatusCd__c",
    "expect_status_value": "נקלטה",
    "expect_log_object": "RequestLog__c"
  }
]
```
- [x] הוסף `smoke_tests` ל-project.json — 2 בדיקות: Submit_Request + Approve_Domain_Manager
- [x] כתוב `cmd_test` ב-sf.py — polling 15s, אימות שדה + לוג, reset אופציונלי

**שימוש:** `python sf.py test`  
**קובץ:** `sf.py`, `projects/motsf/project.json`  
**סטטוס:** ✅ הושלם 2026-06-14 (טרם הורץ על org אמיתי)

---

### 2.2 — פיצול CLAUDE.md
**הבעיה:** CLAUDE.md מערבב יומן אבני דרך עם ידע טכני נצחי — קשה לניווט.
**התיקון:** שני קבצים:
- `LESSONS.md` — לקחים על Salesforce API (יציב, ייקרא תמיד)
- `CHANGELOG.md` — אבני דרך עם תאריכים
- `CLAUDE.md` — רזה: מצב נוכחי + הפניות לשני הקבצים

- [x] צור `LESSONS.md` — לקחים טכניים על SF API (יציב)
- [x] צור `CHANGELOG.md` — היסטוריית אבני הדרך
- [x] CLAUDE.md קוצר: מצב נוכחי + ארכיטקטורה + הפניות לקבצים

**סטטוס:** ✅ הושלם 2026-06-14

---

## סדר ביצוע מומלץ

```
שלב 0.1 → 0.2 (מבחן עשן — גלה מה שבור)
    ↓
שלב 1.1 (debug_objects גנרי — קל)
שלב 1.2 (app template גנרי — בינוני)  
שלב 1.3 (post-deploy verify — קריטי)
    ↓
שלב 2.1 (sf.py test — ערך גבוה)
שלב 2.2 (פיצול CLAUDE.md — אדמין)
```

---

## לוג ביצוע

| תאריך | שלב | פעולה | תוצאה |
|-------|-----|--------|--------|
| 2026-06-14 | תכנון | צלילה לקוד + כתיבת תוכנית | ✅ תוכנית מוכנה |
| 2026-06-14 | 1.1 | debug_objects גנרי ב-sf.py + project.json | ✅ הושלם |
| 2026-06-14 | 1.2 | template + regions פרמטריים ב-app.py | ✅ הושלם |
| 2026-06-14 | 1.3 | warn_silent_failures ב-deploy.py + חיבור ל-sf.py | ✅ הושלם |
| 2026-06-14 | 2.1 | cmd_test + smoke_tests ב-project.json | ✅ הושלם |
| 2026-06-14 | 2.2 | פיצול CLAUDE.md → LESSONS + CHANGELOG + רזה | ✅ הושלם |
| 2026-06-14 | 0 | projects/demo — dry-run על כל הגנרטורים | ✅ 2 באגים גולו ותוקנו |
| 2026-06-15 | 2.3 | `sf.py setup` — bootstrap: כל הצעדים מ-JSON בפקודה אחת | ✅ |

---

## שלב 2.3 — `sf.py setup` (bootstrap)

**הבעיה:** הקמת פרויקט דרשה רצף ידני (`fields → flows → home → actions →
dashboard → seed`). `all` עשה רק `fields → flows`. זה נגד הבטחת ה-"פרויקט
חדש = JSON בלבד".

**התיקון:** פקודה `setup` שמריצה את הרצף המלא בסדר נכון, **עוצרת על הכשל
הראשון**, ומדלגת ברוך על צעדים שקובץ הקלט שלהם חסר (demo בלי
dashboard/actions מדלג אותם). הלוגיקה לבחירת צעדים חולצה ל-`setup_steps()`
— פונקציה טהורה שנבדקת offline (3 בדיקות, סה"כ 33).

**שימוש:** `python sf.py setup`
**קובץ:** `sf.py`, `tests/test_setup.py`
