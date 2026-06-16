# צעדים ידניים — מה שלא עובר דרך ה-API

רשימה מצטברת של כל מה שחייב (או עדיף) לעשות ביד ב-Salesforce Setup.
כל השאר בפרויקט הזה עובר דרך `python sf.py ...`.

## ✅ בוצעו כבר (לא צריך לחזור עליהם ב-org הזה)

### 1. הקמת Connected App לאימות JWT (חד-פעמי לכל org)
Setup → App Manager → New Connected App: OAuth scopes (`api`, `refresh_token`,
`offline_access`), Use digital signatures + העלאת certificate, אישור prepolicy
ל-username. התוצרים: `server.key` + Consumer Key (נשמרים ב-`Agentic.txt`).
**בלי זה שום סקריפט לא רץ.**

### 2. הפעלת עמוד הבית המותאם (חד-פעמי לכל עמוד)
שיוך FlexiPage כעמוד בית לאפליקציה **לא נתמך ב-Metadata API** —
ה-deploy של `actionOverrides` על standard-home נכשל עם:
`0M0... does not exist or is not a valid override for action View`
(מגבלה ידועה; גם ל-Gearset יש דף עזרה על השגיאה הזו).

הפתרון הידני (בוצע 2026-06-10):
1. Setup → Lightning App Builder → **MOTSF_Home** → Edit
2. **Activation...** → טאב **App Default** → **Assign as App Default**
3. סימון **מנהלת תחום יבוא** → Next → Save

**חשוב:** ההפעלה נשמרת לתמיד. עדכוני תוכן לעמוד (`python sf.py home`)
עוברים דרך ה-API בלי קליקים נוספים — רק ההפעלה הראשונית ידנית.

### 3. שיוך אפליקציה חדשה לפרופיל (חד-פעמי לכל אפליקציה)
`CustomApplication` שנפרסת דרך Metadata API **אינה גלויה אוטומטית** לאף פרופיל,
ולכן לא תופיע ב-App Launcher עד שמשייכים אותה ידנית:
1. Setup → **App Manager** → ליד האפליקציה → ▼ → **Edit**
2. **User Profiles** → סמן את הפרופיל שלך (System Administrator / מנהלת תחום יבוא) → Save
(לחלופין: Setup → Profiles → הפרופיל → Custom App Settings → Visible.)

> **הערה (registration_requirements):** ה-`actionOverride` על standard-home אינו
> נפרס יותר יחד עם האפליקציה (גרם ל-rollback ולכך שאפליקציה חדשה לא נוצרה כלל).
> `sf.py home` פורס כעת את האפליקציה בלי ה-override; שיוך עמוד הבית = צעד 2 למעלה
> (Lightning App Builder → Activation → Assign as App Default).

## ⏳ אולי יידרשו בעתיד

### Deploy של Flows כפעילים
אם deploy של Flow ייכשל עם שגיאה על active:
Setup → Process Automation Settings → ✔ **Deploy processes and flows as active**
(ב-org הזה לא נדרש — הזרימות נפרסו פעילות בלי השינוי.)

### אינטגרציות אמיתיות (כשיהיו URL ואישורים)
החלפת זרימות ה-`Stub_Check_*` ב-Named Credential אמיתי תדרוש:
Setup → Named Credentials → הזנת ה-URL והאישורים של השירות (סודות לא עוברים ב-API).

### תבניות מייל
אם יוחלט לממש את 3 התראות המייל — כתובות הנמענים האמיתיות וברירת
ה-Deliverability של ה-sandbox (Setup → Deliverability → All Email) ידניות.

## ~~שיבוץ הדשבורד בעמוד הבית~~ ✅ נפתר דרך ה-API (2026-06-11)
הקידוד האמיתי נלמד דרך `sf.py retrieve FlexiPage:MOTSF_Home` אחרי הוספה
ידנית חד-פעמית: הרכיב הוא `desktopDashboards:embeddedDashboard` עם
`dashboardName`. הוטמע במחולל — `sf.py home` פורס את הדשבורד בעצמו.
