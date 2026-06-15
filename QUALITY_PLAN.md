# תוכנית איכות — בדיקות + validate + CI (שלב 3)

**מטרה:** רשת ביטחון לכל שינוי עתידי ב-sftools, בלי תלות ב-org חי.
שלושה רכיבים שמחזקים זה את זה: ולידציה offline, בדיקות יחידה, ו-CI.

**עדכון אחרון:** 2026-06-15
**ענף:** `claude/determined-gauss-osgzck`

---

## רקע — מה גילתה הצלילה (2026-06-15)

1. **אין אף בדיקה בפרויקט** — הגנרטורים הם פונקציות טהורות שמחזירות XML,
   מתאימות מושלם ל-unit tests בלי org. שני הבאגים ממבחן-העשן
   (`picklist_values`, `relationship_name`) היו נתפסים מיד בבדיקה.
2. **ה-dry-run תועד כתהליך ידני** (IMPROVEMENT_PLAN שלב 0.2) — אין פקודה.
3. **צימוד קריטי:** `import sftools.generators.*` מושך את `jwt` דרך
   `sftools/__init__.py` (`from .auth import ...`). כלומר אי אפשר לבנות XML
   בלי ערימת ה-auth. חוסם validate/בדיקות/CI offline.
4. **אין `requirements.txt` ואין CI** (`.github/workflows` ריק).
5. `API_VERSION="60.0"` קשיח ב-7 מקומות (תועד כבר כ"תפירה קלה").

---

## שלב 3.1 — ניתוק הגנרטורים מ-auth (enabler) ✅

**הבעיה:** `sftools/__init__.py` מייבא `auth` (→ `jwt`) באופן eager, כך שכל
`import sftools.generators.X` דורש את כל ערימת ה-auth.

**התיקון:** lazy import ב-`__init__.py` (PEP 562 `__getattr__`) —
`from sftools import load_config, jwt_login, SfClient` ממשיך לעבוד,
אבל `import sftools.generators.fields` לא מושך עוד את `jwt`.

- [x] `sftools/__init__.py` → lazy `__getattr__`
- [x] `sf.py` — ייבוא auth/client הועבר לתוך `main()` (validate לא דורש jwt)
- [x] אימות: `from sftools.deploy import package_xml` עובד בלי jwt

---

## שלב 3.2 — `sf.py validate` (dry-run offline) ✅

**מטרה:** `python sf.py validate` טוען את כל ה-JSON, מריץ את כל הגנרטורים,
מאמת שכל קובץ XML שנוצר תקין (well-formed) — בלי `jwt_login`, בלי org.

- [x] `cmd_validate(project)` — fields / flows / home / dashboard / actions / layouts
- [x] דילוג רך על קבצים חסרים (demo בלי dashboard/layouts/quick_actions)
- [x] אימות well-formed XML לכל קובץ מיוצר (`xml.dom.minidom`)
- [x] חילוץ `_prepare_flow_specs()` משותף ל-`cmd_flows` ול-`cmd_validate`
- [x] רץ בלי org על `projects/motsf` ו-`projects/demo`

---

## שלב 3.3 — בדיקות יחידה (pytest) ✅

**מטרה:** `tests/` שמריץ כל גנרטור על שני הפרויקטים ובודק תכונות אמיתיות
שנלמדו ב-LESSONS.md (well-formed, אלמנטים אלפביתיים בזרימות, וכו').

- [x] `tests/test_generators.py` — fields/flows/home/reports/actions/layouts
- [x] בדיקת רגרסיה לשני הבאגים (`picklist_values`/`values`, `relationship_name`)
- [x] בדיקה שכל הקבצים שנוצרים הם well-formed XML
- [x] `tests/test_validate.py` — `cmd_validate` ירוק על motsf + demo
- [x] `pytest` עובר מקומית

---

## שלב 3.4 — אריזה + CI ✅

- [x] `requirements.txt` (requests, pyjwt, simple-salesforce, pytest)
- [x] `.github/workflows/ci.yml` — מריץ `pytest` + `sf.py validate` על כל PR
- [x] בלי סודות / בלי org — רץ על הגנרטורים הטהורים בלבד

---

## לוג ביצוע

| תאריך | שלב | פעולה | תוצאה |
|-------|-----|--------|--------|
| 2026-06-15 | תכנון | צלילה לקוד + כתיבת תוכנית | ✅ |
| 2026-06-15 | 3.1 | lazy `__init__` + ייבוא auth דחוי ב-sf.py | ✅ הגנרטורים מיובאים בלי jwt |
| 2026-06-15 | 3.2 | `cmd_validate` + `load_flow_specs` משותף | ✅ ירוק על motsf + demo |
| 2026-06-15 | 3.3 | `tests/` — 17 בדיקות יחידה | ✅ pytest עובר |
| 2026-06-15 | 3.4 | `requirements.txt` + `.github/workflows/ci.yml` | ✅ |

---

## תוצאה

`python sf.py validate` ו-`pytest` רצים offline (בלי org, בלי jwt) ועוברים.
CI מריץ את שניהם על כל push/PR. כל שינוי עתידי בגנרטורים מקבל רשת ביטחון.

### רעיונות להמשך
- [x] `api_version` ב-project.json במקום `60.0` קשיח — נקרא דרך `sf.api_version()`
      ומשורשר לכל הגנרטורים, ל-package.xml ול-SfClient (ברירת מחדל 60.0)
- [x] סכמת JSON לקבצי הפרויקט (שגיאות קונפיג ברורות מוקדם) — `sftools/config.py`,
      רץ ראשון ב-`sf.py validate`; בדיקות מבנה לכל קובץ בלי תלות חיצונית
- [x] ניקוי שורש הריפו: כפילויות מיושנות (`BRINGOBJECTS.py`/`CREATE_ENTITY.py`)
      נמחקו (גרסאות מתוחזקות כבר ב-`legacy/`), `diag_flow.py` הועבר ל-`legacy/`
      עם תיקון נתיב; נוסף `legacy/README.md`
- [ ] השלמת 9 הזרימות הנדחות (מייל, PDF, אינטגרציות)

| 2026-06-15 | 3.5 | `api_version` פרמטרי (project.json) + בדיקה | ✅ 18 בדיקות |
| 2026-06-15 | 3.6 | `sftools/config.py` — ולידציית סכמה + חיבור ל-validate | ✅ 24 בדיקות |
| 2026-06-15 | 3.7 | ניקוי שורש הריפו → `legacy/` + README | ✅ בשורש רק sf.py |
| 2026-06-15 | 3.8 | ולידציה חוצת-קבצים: שלמות הפניות ברמת האובייקט | ✅ 30 בדיקות |
| 2026-06-15 | 3.9 | ruff (lint) ב-CI + `pyproject.toml` + תיקון ממצאים | ✅ CI: ruff+pytest+validate |

---

## שלב 3.8 — ולידציה חוצת-קבצים (שלמות הפניות) ✅

**הבעיה:** `config.py` אימת כל קובץ *בנפרד*. בפילוסופיית "פרויקט חדש = JSON
בלבד", רוב הטעויות הן הפניות שבורות בין קבצים (טאב/זרימה/דוח שמפנה לאובייקט
שלא ברשימת `objects`, או שם אובייקט עם טעות-כתיב).

**התיקון:** `_check_references()` ב-`config.py`, רץ אחרי האימות המבני בתוך
`validate_project_config` (כך ש-`sf.py validate`, CI והבדיקות מקבלים אותו חינם):
- כל אובייקט שמופנים אליו (fields / flows.creates / tabs / create_tabs /
  lists / list_views / quick_actions / layouts / dashboard.reports /
  debug_objects / smoke_tests) חייב להיות מוצהר ב-`project.json.objects`
- `fields.json`: יעד ה-Lookup (`reference_to`) מוצהר; כפילות `(object, name)`

**גבול מודע:** `fields.json` הוא מלאי *חלקי* (רק שדות ש-sftools פורס; שאר
ה-`__c` כבר קיימים ב-org). לכן בדיקת *קיום שדה* offline תייצר false-positives
ואינה נעשית — רק רמת-אובייקט (אפס false-positives). תלות-השדות של זרימות
נבדקת מול ה-org ב-`cmd_flows`. אובייקטים סטנדרטיים (User, `standard-home`) מדולגים.

---

## שלב 3.9 — ruff (lint) ב-CI ✅

**הבעיה:** הקוד היה מנוקד ב-`# noqa: BLE001` (כוונה לאכוף lint) אבל שום linter
לא רץ ב-CI — רגרסיות סגנון/imports מתים/באגים זעירים לא נתפסו.

**התיקון:** `ruff` כ-linter יחיד (offline, מהיר), רץ ראשון ב-`ci.yml`:
- `pyproject.toml`: `line-length = 100` (תואם לסגנון הקיים, הערות בעברית ארוכות),
  `select = E,W,F,B,BLE,C4`, `legacy/` ו-`retrieved/` מוחרגים
- תוקנו 16 ממצאים: import מת (`fls_gaps`), שמות עמומים (`l`→`ln`),
  `zip(strict=False)`, משתנה-לולאה לא בשימוש, ושורות ארוכות פוצלו
- `ruff check .` ירוק; `pytest` (30) ו-`validate` ממשיכים לעבור
