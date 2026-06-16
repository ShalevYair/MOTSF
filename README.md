# sftools — ערכת כלים לניהול Salesforce דרך API

ערכה גנרית להקמת פרויקט Salesforce שלם — שדות, זרימות, עמודי בית, דשבורדים,
Quick Actions ו-Page Layouts — **מתוך קבצי JSON בלבד, בלי קוד חדש**.
פרויקט חדש = תיקייה חדשה תחת `projects/` עם קבצי הגדרה.

> **MOTSF** (מערכת רישיונות יבואן) הוא פרויקט הניסוי הראשון של הערכה ומשמש
> כדוגמה מלאה תחת `projects/motsf/`.

## התקנה

```bash
pip install -r requirements.txt          # ליבה + כלי בדיקה (offline)
# התקנה רפרודוקטיבית (גרסאות נעולות, כמו ב-CI):
pip install -r requirements.txt -c constraints.txt

# התקנה כחבילה — יוצר את הפקודה `sf` (זהה ל-`python sf.py`):
pip install -e .
```

נדרש Python 3.10+ (ראו מטריצת ה-CI: 3.10–3.12).

## Quick start

הפקודות הבסיסיות רצות **offline — בלי org ובלי סודות**:

```bash
python sf.py validate                          # dry-run: מאמת את כל ה-JSON וה-XML שייווצר
python sf.py --project projects/demo validate  # אותו דבר על פרויקט הדמו
# אחרי pip install -e . אפשר גם: sf validate
```

הקמה מלאה מול org (דורשת אימות — ראו למטה):

```bash
python sf.py setup     # bootstrap: כל הצעדים מ-JSON בפקודה אחת (שדות → ... → דמו)
```

## אימות מול org

JWT Bearer Flow — דורש `server.key` וקובץ `Agentic.txt` (Base URL, Username,
Consumer Key) בשורש. ב-Windows: הרץ `chcp 65001` לפני הפקודה.

## בדיקות ואיכות

```bash
ruff check .                                   # lint
python -m pytest -q                            # בדיקות יחידה (offline)
python -m pytest -q --cov=sftools              # עם מדידת כיסוי
```

ה-CI (`.github/workflows/ci.yml`) מריץ את שלושתם — ruff, pytest עם סף כיסוי,
ו-`sf.py validate` על כל פרויקט — בכל push/PR, על Python 3.10–3.12.

## תיעוד נוסף

| קובץ | תוכן |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | ארכיטקטורה מלאה, מדריך ה-CLI, ומצב הפרויקט — **המקור המוסמך** |
| [`ROADMAP.md`](ROADMAP.md) | backlog מתועדף לעבודה הבאה |
| [`LESSONS.md`](LESSONS.md) | לקחים טכניים על Salesforce API |
| [`CHANGELOG.md`](CHANGELOG.md) | היסטוריית אבני דרך |
