# ROADMAP — תכנית ביצוע לשיחה הבאה

**נוצר:** 2026-06-15
**הקשר:** שלבים 1–3 (גנריזציה + רשת ביטחון + CI) ושלב 4 (שיפורי איכות:
ולידציה חוצת-קבצים, ruff, `sf.py setup`, `soql_quote`) הושלמו ומוזגו ל-main.
הקובץ הזה הוא ה-backlog הבא — פריטים מבוססי-קוד, מתועדפים, עם קריטריוני קבלה.

> **✅ בוצע (offline):** R1, R2, R3, R4, R5, R7, R8, R11 — ראו `CHANGELOG.md`.
> **✅ R6 (`sf.py diff`):** הקוד + הבדיקות נכתבו ונבדקו offline (לוגיקת drift
> טהורה + client ממוקא). נותר רק **אימות מול org חי** (ראו `NEXT_STEPS.md`).
> **נותרו (דורשים גישה ל-Sandbox):** **R9** (9 הזרימות הנדחות),
> **R10** (setup/test מול org חי), אימות חי של R6.

> **איך לקרוא:** כל פריט מתויג `[offline]` (נכנס ל-CI/בדיקות, בלי org) או
> `[org]` (דורש `server.key` + `Agentic.txt` והרצה ידנית מול ה-Sandbox).
> רשת הביטחון הנוכחית: `ruff check .` + `pytest` (37) + `sf.py validate`.
> הרץ אותה לפני ואחרי כל שינוי.

---

## עדיפות גבוהה — quick wins (offline)

### R1 — `README.md` לשורש הריפו `[offline]`
**בעיה:** אין `README.md` — דף הנחיתה של GitHub ריק. `CLAUDE.md` משרת כתיעוד
פנימי אבל אינו מכוון למבקר חיצוני.
**תיקון:** `README.md` קצר: מה הפרויקט, התקנה (`pip install -r requirements.txt`),
quick-start (`sf.py validate` / `sf.py setup`), והפניה ל-`CLAUDE.md` לעומק.
**קבלה:** הדף נקרא ב-GitHub; אין כפילות מתחזקת מול CLAUDE.md (הפניה, לא העתקה).
**מאמץ:** נמוך.

### R2 — פינון תלויות + מטריצת Python ב-CI `[offline]`
**בעיה:** `requirements.txt` עם `>=` בלבד — ה-CI לא רפרודוקטיבי; רץ רק על
Python 3.11.
**תיקון:** לשקול `constraints.txt`/pin לגרסאות שנבדקו; מטריצת `python-version:
[3.9, 3.11, 3.12]` ב-`ci.yml`.
**קבלה:** CI ירוק על כל גרסאות המטריצה; התקנה דטרמיניסטית.
**מאמץ:** נמוך.

### R3 — retry/backoff ב-`SfClient` `[offline]` (בדיקה עם mock)
**בעיה:** `soql` / `tooling_query` / `insert` (`client.py`) קוראים פעם אחת;
Salesforce מחזיר 500/timeout חולפים — הרצה ארוכה (setup) נופלת על רעש רשת.
**תיקון:** עטיפת retry קצרה (exponential backoff, ~3 ניסיונות) ל-GET/POST,
מופעלת רק על שגיאות חולפות (5xx/timeout), לא על 4xx.
**קבלה:** בדיקת יחידה עם `requests` ממוקא שמדמה 500 ואז 200; אין שינוי התנהגות
על הצלחה.
**מאמץ:** נמוך-בינוני.

---

## עדיפות גבוהה — הרחבת רשת הביטחון (offline)

### R4 — `projects/demo` מכסה את כל הגנרטורים `[offline]`
**בעיה:** demo מדלג על `dashboard` / `layouts` / `quick_actions`, ולכן
`validate` והבדיקות מאמתים את הגנרטורים האלה רק על motsf (פרויקט אחד). פרויקט
שני אמיתי שמפעיל את כולם ייתפס באגי-תפירה מוקדם יותר.
**תיקון:** להוסיף ל-demo `dashboard.json` + `layouts.json` + `quick_actions.json`
מינימליים (Widget__c). לעדכן `tests/` ו-`ci.yml` בהתאם.
**קבלה:** `sf.py --project projects/demo validate` מריץ 6 צעדים (לא מדלג);
הבדיקות עוברות.
**מאמץ:** בינוני.

### R5 — `pytest-cov` + סף כיסוי ב-CI `[offline]`
**בעיה:** אין מדידת כיסוי — קל להוסיף קוד לא-מכוסה בלי לשים לב.
**תיקון:** `pytest --cov=sftools --cov-fail-under=N` ב-CI (N סביר, למשל 75).
**קבלה:** CI נכשל אם הכיסוי יורד מתחת לסף.
**מאמץ:** נמוך.

---

## עדיפות בינונית — יכולות חדשות

### R6 — `sf.py diff` — השוואת JSON מול org `[org]`
**בעיה:** `inspect` מראה רק FLS gaps. אין דרך לראות *לפני* deploy מה ב-JSON
חסר/שונה ב-org (שדות, זרימות, layouts).
**תיקון:** פקודה שמצליבה את ה-JSON של הפרויקט מול מלאי ה-org (Tooling) ומדפיסה
טבלת drift: חסר ב-org / קיים-בלבד-ב-org / תואם. בונה על `inventory.real_fields`
ו-`verify_flows` הקיימים.
**קבלה:** על motsf אחרי `setup` מלא — "אין drift"; אחרי הוספת שדה ל-JSON —
מציג אותו כחסר.
**מאמץ:** בינוני-גבוה.

### R7 — אריזת `sftools` כחבילה + entry point `[offline]`
**בעיה:** `sf.py` הוא סקריפט בודד; אין התקנה נקייה.
**תיקון:** הרחבת `pyproject.toml` עם `[project]` metadata ו-`console_scripts`
(`sf = sftools.cli:main`). העברת ה-CLI מ-`sf.py` למודול תחת החבילה (עם שמירת
תאימות `python sf.py`).
**קבלה:** `pip install -e .` ואז `sf validate` עובד; הבדיקות עוברות.
**מאמץ:** בינוני.

### R8 — השלמת `soql_quote` ב-`cmd_test` + escaping אחיד `[offline]`
**בעיה:** `cmd_test` (`sf.py`) משרשר `rid` ישירות (בטוח — Id מה-org), אבל
לעקביות מלאה כדאי לעבור דרך `soql_quote`. ה-`where` ב-`find_record` הוא פרגמנט
SOQL מכוון — להשאיר.
**קבלה:** ruff ירוק; אין שינוי התנהגות.
**מאמץ:** נמוך (cleanup).

---

## עדיפות נמוכה / תלוי-org — domain ותחזוקה

### R9 — השלמת 9 הזרימות הנדחות `[org]`
**בעיה:** 3 התראות מייל, `generate_license_pdf`, `send_license_to_importer`,
`add_required_document_by_*`, `update_importer_on_license_approval`,
`update_license_product_expiration` — נדחו (ראו `CHANGELOG.md`). חלקן דורשות
יכולות org (Email Alerts, Apex/Flow-actions) שאינן ב-Flow טהור.
**תיקון:** לכל זרימה — להחליט אם ניתנת ל-Flow גנרי או דורשת הרחבת גנרטור;
לתעד ב-`MANUAL_STEPS.md` את מה שלא עובר ב-API.
**מאמץ:** גבוה, מדורג.

### R10 — הרצת `setup` + `test` מול org אמיתי `[org]`
**בעיה:** `sf.py test` (smoke_tests) ו-`sf.py setup` נכתבו אך **טרם הורצו** מול
Sandbox חי (ראו IMPROVEMENT_PLAN 2.1).
**תיקון:** הרצה ידנית מקצה-לקצה; תיקון מה שמתגלה; עדכון `CHANGELOG.md`.
**מאמץ:** בינוני (ידני, תלוי גישה ל-org).

### R11 — ניקוי `legacy/` והתלות `simple-salesforce` `[offline]`
**בעיה:** `legacy/` עדיין בריפו וגורר את `simple-salesforce` ל-`requirements.txt`
(תלות שלא נחוצה לערכה החדשה).
**תיקון:** לשקול העברת `legacy/` ל-tag/branch היסטורי והסרת התלות מ-requirements
(או הפרדה ל-`requirements-legacy.txt`).
**קבלה:** התקנת ליבה בלי `simple-salesforce`; הבדיקות וה-CI עוברים.
**מאמץ:** נמוך.

---

## סדר ביצוע מומלץ

```
גל 1 (offline, quick wins):   R1 → R2 → R3 → R8 → R11
גל 2 (offline, רשת ביטחון):   R4 → R5
גל 3 (יכולות):                R7 → R6
גל 4 (org/domain):            R10 → R9
```

> התחל מ-R1 (README) ו-R4 (כיסוי demo) — ערך גבוה, offline, מחזקים את מה
> שכבר נבנה. R6 (`diff`) הוא הפיצ'ר בעל הערך הגבוה ביותר ל-dev-loop אבל דורש
> org לאימות, אז קבע אותו אחרי שיש גישה.

---

## הערות סביבה (לא בהכרח שינוי בריפו)

- **`main` המקומי בקונטיינר** עלול להצביע על היסטוריה יתומה/ישנה (לגאסי) שאינה
  `origin/main`. אם `git merge` מתלונן על "unrelated histories" — אל תמזג דרכו;
  דחוף את ענף הפיתוח ישירות כ-fast-forward: `git push origin <branch>:main`
  (רק אחרי `git merge-base --is-ancestor origin/main <branch>` שמחזיר 0).
</content>
