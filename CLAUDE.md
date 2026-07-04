# sftools — ערכת כלים לניהול Salesforce דרך API

**המטרה:** ערכה גנרית שניתן להרכיב עליה כל פרויקט Salesforce.
פרויקט חדש = תיקייה חדשה תחת `projects/` עם קבצי JSON בלבד. אפס קוד חדש.

> **MOTSF** (מערכת רישיונות יבואן) — פרויקט הניסוי הראשון של הערכה.

---

## קבצי ידע

| קובץ | תוכן |
|---|---|
| `LESSONS.md` | לקחים טכניים על Salesforce API — יציב, לקרוא תמיד |
| `CHANGELOG.md` | היסטוריית אבני דרך עם תאריכים |
| `IMPROVEMENT_PLAN.md` | תוכנית שיפור הערכה + לוג ביצוע (שלבים 1–2) |
| `QUALITY_PLAN.md` | תוכנית איכות: validate + בדיקות + CI (שלב 3) |
| `ROADMAP.md` | backlog מתועדף לשיחה הבאה (offline מול org) |
| `MANUAL_STEPS.md` | צעדים ידניים חד-פעמיים שלא עוברים ב-API |

---

## ארכיטקטורה

```
sftools/                  ← הערכה הגנרית
  auth.py                 ← JWT Bearer Flow
  client.py               ← SfClient: SOQL / Tooling / Composite / describe
  deploy.py               ← Metadata Deploy ZIP (SOAP) + warn_silent_failures
  retrieve.py             ← Metadata Retrieve ZIP
  inventory.py            ← מלאי שדות אמיתי (Tooling, עוקף FLS)
  fls.py                  ← Permission Sets / FieldPermissions
  config.py               ← ולידציית סכמה + הפניות חוצות-קבצים (שגיאות קונפיג ברורות)
  generators/fields.py    ← XML לכל סוגי השדות
  generators/flows.py     ← XML לזרימות: ולידציה + פעולה
  generators/app.py       ← FlexiPage, CustomTab, ListView, CustomApplication
  generators/layouts.py   ← Page Layouts
  generators/quickactions.py ← Quick Actions
  generators/reports.py   ← Reports + Dashboards
  seed.py                 ← רשומות דמו עם aliases, אידמפוטנטי
  commands.py             ← מימוש הפקודות (cmd_*) + helpers משותפים
  cli.py                  ← נקודת כניסה דקה: argparse + dispatch; נקודת כניסה `sf`

projects/motsf/           ← הגדרות הפרויקט כדאטה (JSON)
  project.json            ← ישויות, Permission Set, פרופיל, smoke_tests
  fields.json             ← שדות Lookup/Checkbox
  flows_validations.json  ← זרימות ולידציה (before_save)
  flows_actions.json      ← זרימות פעולה (after_save)
  app_home.json           ← עמוד בית, טאבים, List Views
  dashboard.json          ← דוחות + דשבורד
  quick_actions.json      ← Quick Actions
  layouts.json            ← Page Layouts
  seed.json               ← רשומות דמו

projects/demo/            ← פרויקט מבחן עשן גנרי (Widget__c)
projects/registration_requirements/ ← מערכת ניהול הוראות רישום (8 אובייקטים)

sf.py                     ← shim תאימות → sftools.cli.main (python sf.py עדיין עובד)

tests/                    ← בדיקות יחידה (pytest) לגנרטורים — offline, בלי org
.github/workflows/ci.yml  ← CI: ruff + pytest(+cov) + validate; מטריצת Python 3.10–3.12
pyproject.toml            ← אריזה ([project] + script `sf`) + תצורת ruff
requirements.txt          ← תלויות ליבה+בדיקות; constraints.txt = נעילה ל-CI
requirements-legacy.txt   ← simple-salesforce (legacy/ בלבד)
```

> **אריזה:** `pip install -e .` מתקין את החבילה ויוצר את הפקודה `sf`
> (זהה ל-`python sf.py`). הפקודות ב-CLI למטה עובדות בשתי הצורות.

---

## CLI

```bash
python sf.py validate        # dry-run offline: מריץ את כל הגנרטורים, מאמת XML (בלי org)
python sf.py diff            # drift: מה ב-JSON עדיין חסר/לא-פעיל ב-org (לפני deploy)
python sf.py inspect         # מלאי שדות אמיתי מול נראה (FLS gaps)
python sf.py objects         # יצירת CustomObject חדשים מ-project.json (מדלג על קיימים)
python sf.py fields          # פריסת שדות חסרים + FLS
python sf.py flows           # פריסת זרימות
python sf.py home            # עמוד בית + טאבים + List Views
python sf.py layouts         # Page Layouts
python sf.py actions         # Quick Actions
python sf.py dashboard       # דוחות + דשבורד
python sf.py seed            # רשומות דמו
python sf.py test            # בדיקת end-to-end (smoke_tests ב-project.json)
python sf.py setup           # bootstrap: כל הצעדים מ-JSON בפקודה אחת (עוצר על כשל)
python sf.py all             # fields → flows
python sf.py retrieve Type:Member   # משיכת מטאדאטה מה-org
python sf.py debug-fields    # טיפוסי שדות + ערכי picklist (debug_objects)

python sf.py --project projects/אחר fields   # פרויקט אחר
```

---

## אימות

JWT Bearer Flow — `server.key` + `Agentic.txt` (Base URL, Username, Consumer Key).
**Windows:** `chcp 65001` לפני הרצה.

---

## מצב MOTSF (2026-06-14)

- ✅ 38 שדות Lookup/Checkbox + FLS מלא
- ✅ 31 זרימות פרוסות (8 ולידציות + 8 מגן-כפתורים + 11 פעולה + 4 stubs)
- ✅ עמוד בית + דשבורד + דוחות
- ✅ 6 List Views מסוננות לפי סטטוס
- ✅ sftools גנרית (שלבים 1+2 — ראו IMPROVEMENT_PLAN.md)
- ✅ `projects/demo/` — פרויקט מבחן עשן גנרי (Widget__c) עבר dry-run
- ✅ רשת ביטחון (שלב 3 — ראו QUALITY_PLAN.md): `sf.py validate` offline
  (סכמה + הפניות חוצות-קבצים + dry-run), בדיקות יחידה (pytest, 64 בדיקות),
  CI ב-GitHub Actions

### ישויות
| שם מערכתי | שם API |
|---|---|
| `request` | `Request__c` |
| `request_product` | `RequestProduct__c` |
| `request_document` | `RequestDocument__c` |
| `license` | `License__c` |
| `license_product` | `LicenseProduct__c` |
| `license_agent` | `LicenseAgent__c` |
| `license_status_log` | `LicenseStatusLog__c` |
| `license_product_status_log` | `LicenseProductStatusLog__c` |

### sftools — לקחים מה-dry-run (2026-06-14)
- `fields.json` Picklist: מפתח `"picklist_values"` **או** `"values"` (שניהם תקינים)
- `fields.json` Lookup: `"relationship_name"` אופציונלי — נגזר אוטומטית אם חסר
- `warn_silent_failures()` מחובר אחרי כל deploy של שדות/זרימות
- `sf.py test` — בדיקת end-to-end, `smoke_tests` ב-project.json
- `sf.py debug-fields` — קורא `debug_objects` מ-project.json (לא רשימה קשיחה)
- `home_flexipage_xml` — `template` + `regions` פרמטריים עם ברירות מחדל
- `api_version` ב-project.json (אופציונלי, ברירת מחדל 60.0) — משורשר לכל הגנרטורים

### זרימות שנדחו (9)
3 התראות מייל, generate_license_pdf, send_license_to_importer,
add_required_document_by_*, update_importer_on_license_approval,
update_license_product_expiration — ראו CHANGELOG.md לפרטים.
