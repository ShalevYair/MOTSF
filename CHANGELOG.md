# CHANGELOG.md — היסטוריית אבני הדרך

---

## 2026-06-16 — פרויקט `registration_requirements` + שיפורים גנריים

- **פרויקט חדש `projects/registration_requirements`** (הוראות רישום) — 7 אובייקטים
  מותאמים + `Importer__c` בשימוש חוזר מ-MOTSF, 103 שדות, 3 ולידציות + 14 פעולות,
  אפליקציה + עמוד בית + 6 List Views, 4 דוחות + דשבורד, 15 Quick Actions, seed דמו.
  נפרס מלא ל-org
- **פקודה גנרית חדשה `sf.py objects`** — יצירת `CustomObject` חדש דרך Metadata API
  (קודם הערכה ידעה לפרוס רק שדות). רצה ראשונה ב-`setup`, מדלגת על אובייקטים קיימים
- **תיקון גנרי ב-`warn_silent_failures`** — Tooling API לא תומך ב-semi-join; הוחלף
  בשאילתה דו-שלבית (DurableId → CustomField). היה מפיל את בדיקת הכשלים אחרי כל deploy
- **תיקון גנרי ב-`generators/app.py`** — `CustomApplication` נפרסת בלי ה-actionOverride
  על דף הבית (`with_home_override=False`). הכשל של ה-override גלגל אחורה את כל ה-deploy
  וגרם לכך שאפליקציה *חדשה* כלל לא נוצרה ב-org
- `MANUAL_STEPS.md` — נוסף צעד שיוך אפליקציה חדשה לפרופיל (App Manager → User Profiles)
- `tests/` — עודכנו בדיקות ה-setup לצעד ה-objects החדש (64 בדיקות עוברות)

---

## 2026-06-16 — ROADMAP R6: `sf.py diff` (drift JSON↔org)

- פקודה חדשה `sf.py diff` — מצליבה את ה-JSON של הפרויקט מול ה-org *לפני*
  deploy ומדפיסה drift: שדות שב-JSON וחסרים ב-org, וזרימות חסרות/לא-פעילות.
  בונה על `inventory.real_fields` ועל `FlowDefinition` (Tooling)
- לוגיקת ה-drift חולצה לפונקציות טהורות (`field_drift`, `flow_drift`,
  `diff_in_sync`) — נבדקות offline, כולל `cmd_diff` מקצה-לקצה עם client ממוקא
  (11 בדיקות ב-`tests/test_diff.py`); אין צורך ב-org לבדיקה
- מודע ל-`fields.json` כמלאי *חלקי*: מדווח רק על drift לכיוון deploy (JSON→org),
  לא על שדות org שאינם ב-JSON (אלה צפויים)
- **נותר:** אימות מול org חי (ראו `NEXT_STEPS.md`)
- `tests/` — 64 בדיקות (מ-53); כיסוי 48%→50%

---

## 2026-06-16 — פיצול `cli.py` + הרחבת כיסוי + ניקוי שורש

- **פיצול `cli.py` (719 שורות):** מימוש הפקודות + ה-helpers עבר ל-`sftools/
  commands.py`; `cli.py` נשאר דק (argparse + dispatch) ומייצא מחדש לשם תאימות
  לאחור (`from sftools import cli` ואז `cli.cmd_validate` וכו') — בלי שינוי
  התנהגות, ה-shim `sf.py` וה-entry point `sf` עובדים כרגיל
- **בדיקות חדשות ל-helpers הטהורים** (`tests/test_cli.py`): `api_version`,
  `load_project`, `load_json`, `header`, `load_flow_specs`, dispatch של
  `main()` במסלול `validate` (offline) — `cli.py` 24%→52%, כיסוי כולל 44%→48%
- **סף כיסוי ב-CI** הועלה 40→45 (רצפת רגרסיה אמיתית)
- **ניקוי שורש הריפו:** קבצי האפיון הכבדים (`*.xlsx`/`*.csv`/`WHATISPOSSIBLE.txt`/
  `objectsandfields.md`) הועברו ל-`docs/` — דף הנחיתה ב-GitHub נקי (`git mv`,
  ההיסטוריה נשמרה)
- `tests/` — 53 בדיקות (מ-42)

---

## 2026-06-16 — ROADMAP R7: אריזת sftools כחבילה
- ה-CLI עבר מ-`sf.py` (סקריפט בודד) ל-`sftools/cli.py` (`git mv` — היסטוריה נשמרה)
- `pyproject.toml` — `[build-system]` + `[project]` metadata + `[project.scripts]`
  (`sf = sftools.cli:main`). `pip install -e .` יוצר את הפקודה `sf`
- `sf.py` בשורש = shim דק → `sftools.cli.main` (תאימות: `python sf.py` עדיין עובד)
- `load_config()` בלי ארגומנט — מאתר server.key/Agentic.txt מ-cwd (ואז ההורה),
  נכון גם ל-entry point מותקן
- בדיקות מייבאות `from sftools import cli` (במקום `import sf`); 42 בדיקות עוברות
- `.gitignore` — ארטיפקטי אריזה (`*.egg-info/`, `build/`, `dist/`)
- סף הכיסוי הותאם 50→40: `cli.py` (פקודות org, לא-נבדקות-offline) נכנס כעת
  למדידת `--cov=sftools` (קודם היה מודול עליון מחוץ למדידה)

---

## 2026-06-15 — ROADMAP גל 1+2 (offline): קשיחות, כיסוי, תיעוד
- **R1** `README.md` בשורש — דף נחיתה (התקנה + quick-start), מפנה ל-`CLAUDE.md`
- **R2** קשיחות CI: מטריצת Python `3.10–3.12` + `constraints.txt` (נעילת גרסאות
  ישירות) להתקנה דטרמיניסטית. הרצפה 3.10 — `zip(strict=)` ב-`client.py`
- **R3** retry/backoff ב-`SfClient._request` — חוזר על שגיאות חולפות בלבד
  (5xx זמני / Timeout / ConnectionError), לא על 4xx; backoff מעריכי, 3 ניסיונות
- **R4** `projects/demo` מכסה את כל 6 הגנרטורים (נוספו dashboard/layouts/
  quick_actions ל-Widget__c) — `validate` לא מדלג, באגי-תפירה נתפסים על 2 פרויקטים
- **R5** `pytest-cov` + סף `--cov-fail-under=50` ב-CI (רצפת רגרסיה; המודולים
  תלויי-org אינם ניתנים לבדיקה offline)
- **R8** `cmd_test` עובר דרך `soql_quote(rid)` — escaping עקבי בכל ה-SOQL
- **R11** `simple-salesforce` הופרד ל-`requirements-legacy.txt` — התקנת הליבה רזה
- `tests/` — 42 בדיקות (מ-37): retry transport (4) + setup graceful-skip (1)

---

## 2026-06-15 — שיפורי איכות ושימושיות (שלב 4)
- ולידציה חוצת-קבצים ב-`config.py`: כל אובייקט שמופנים אליו (זרימות, טאבים,
  דוחות, actions, layouts, smoke_tests...) חייב להיות מוצהר ב-`objects` —
  טעויות-כתיב נתפסות offline (רמת-אובייקט בלבד; fields.json מלאי חלקי)
- `ruff` כ-linter ב-CI (`pyproject.toml`, line-length 100) — תוקנו 16 ממצאים
- `sf.py setup` — bootstrap: מקים פרויקט שלם מ-JSON בפקודה אחת, עוצר על כשל,
  מדלג על צעדים בלי קובץ קלט
- `soql_quote()` ב-client.py — escaping עקבי ל-SOQL (seed/fls), מונע שבירה/הזרקה
- היגיינת מסמכים: `NEXT_STEPS.md` רוענן (המשימה הישנה הושלמה)
- `tests/` — 37 בדיקות (מ-24)

---

## 2026-06-15 — רשת ביטחון: validate + בדיקות + CI (שלב 3)
- `sf.py validate` — dry-run offline שמריץ את כל הגנרטורים ומאמת XML, בלי org
- `sftools/__init__.py` הפך ל-lazy (PEP 562) — הגנרטורים מיובאים בלי `jwt`
- `tests/` — 18 בדיקות יחידה (pytest) לגנרטורים, כולל רגרסיה לבאגי ה-dry-run
- `.github/workflows/ci.yml` — מריץ pytest + validate על כל push/PR
- `requirements.txt` — תלויות מתועדות
- `api_version` פרמטרי דרך project.json (במקום `60.0` קשיח ב-7 מקומות)
- `sftools/config.py` — ולידציית סכמה לקבצי ה-JSON, רצה ראשונה ב-`validate`
  (שגיאת מבנה מקבלת הודעה ברורה במקום traceback מהגנרטור)

---

## 2026-06-14 — sftools גנרי (שלב 1)
- `debug_objects` נקרא מ-project.json (לא רשימה קשיחה בקוד)
- `home:desktopTemplate` ו-regions הפכו לפרמטרים עם ברירות מחדל ב-app.py
- `warn_silent_failures()` ב-deploy.py — מזהה כשלים שקטים של SF API אחרי deploy
- `sf.py test` — פקודת בדיקת end-to-end עם smoke_tests ב-project.json
- פיצול CLAUDE.md → LESSONS.md + CHANGELOG.md + CLAUDE.md רזה

---

## 2026-06-11 לילה 2 — List Views לפי סטטוס
- 6 תצוגות מסוננות על Request__c (טיוטות/בבחינה/השלמות/נדחו/אישור מנהל/תשלום)
- מפתח `list_views` חדש ב-app_home.json לתצוגות שלא מוצגות בעמוד הבית
- generators/app.py תומך ב-`filters` + `booleanFilter`
- תוקן באג: כמה תצוגות על אותו אובייקט דרסו זו את זו — עכשיו מקובצות לקובץ אחד

## 2026-06-11 לילה — ולידציות-מגן לכפתורים
- 8 ולידציות before_save חדשות (סה"כ 31 זרימות): כפתור עם תנאי כניסה שלא מתקיים נחסם עם הודעה
- דפוס: `כפתור IsChanged + EqualTo true + תנאי הכניסה הפוך` → customError

## 2026-06-11 ערב — דוחות + דשבורד
- `sf.py dashboard` — 3 דוחות Summary + דשבורד "מרכז בקרה"
- `sf.py retrieve Type:Member` — יכולת חדשה: משיכת מטאדאטה מה-org
- הדשבורד משובץ בעמוד הבית (פוענח דרך retrieve)

## 2026-06-11 — תיקון כפתור ההגשה
- Submit_Request רץ מקצה לקצה — 2 לוגים נוצרים, סטטוס מתעדכן, כפתור מתאפס
- שורש הבאג: שדות StatusCd באובייקטי הלוג הם Picklist בעברית (לא Number)
- `sf.py debug-fields` — פקודת אבחון חדשה

## 2026-06-10 — המערכת חיה מקצה לקצה
- כל 38 שדות Lookup/Checkbox קיימים ונראים + FLS מלא
- כל 23 הזרימות פרוסות ופעילות (8 ולידציות + 11 פעולה + 4 stubs)
- עמוד בית מותאם (MOTSF_Home) + טאבים + List Views
- 19 רשומות דמו (`sf.py seed`)
- sftools אומתה מול org — סקריפטים ישנים הועברו ל-legacy/
- מסכי רשומות ל-6 ישויות + כפתורי תהליך (`sf.py layouts`)
