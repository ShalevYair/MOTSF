# משימות ממתינות למשתמש

הקובץ הזה משמש כ"תיבת דואר" להוראות הרצה כשיש משימה ידנית שממתינה למשתמש
(צעד שדורש org חי עם `server.key` + `Agentic.txt`, או בדיקה ויזואלית בממשק).

## ממתין לאימות מול org חי: `sf.py diff` (R6)

(עודכן: 2026-06-16)

הפקודה `sf.py diff` נכתבה ונבדקה offline (לוגיקת drift טהורה + client ממוקא).
**צעד ידני שנותר** — אימות מול ה-Sandbox:

```bash
chcp 65001                       # Windows בלבד
python sf.py setup               # סנכרון מלא מ-JSON
python sf.py diff                # צפוי: "אין drift — הפרויקט מסונכרן"
# הוסף שדה ל-fields.json (בלי deploy) והרץ שוב:
python sf.py diff                # צפוי: השדה החדש מסומן "חסר ב-org"
```

אם משהו לא תואם — תקן ב-`cmd_diff`/`field_drift`/`flow_drift` ועדכן את
`CHANGELOG.md`. אחרי אימות מוצלח — סמן R6 כהושלם במלואו ב-`ROADMAP.md`.

---

## סטטוס offline: אין משימה ממתינה ✅

(עודכן: 2026-06-15)

כל מה שניתן לאמת offline רץ ב-CI (`ruff` + `pytest` + `sf.py validate`).
פעולות מול org נעשות ידנית עם הפקודות שב-CLAUDE.md — למשל הקמת פרויקט מלא:

```bash
chcp 65001          # Windows בלבד — אחרת UnicodeEncodeError
python sf.py setup  # bootstrap: כל הצעדים מ-JSON בפקודה אחת (עוצר על כשל)
```

> משימות שהושלמו (כולל פריסת 6 ה-List Views המסוננות לפי סטטוס וההדגמות
> בממשק) מתועדות ב-`CHANGELOG.md`. כשתיווצר משימה ידנית חדשה — היא תיכתב כאן.
