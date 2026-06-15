"""
sftools — ערכת כלים גנרית לניהול Salesforce דרך API.

נבנתה מתוך הלקחים של פרויקט MOTSF:
- Metadata Deploy API (ZIP/SOAP) — הדרך האמינה ליצירת מטאדאטה (שדות, Flows, Tabs)
- Tooling API — הדרך לראות מה באמת קיים, בלי תלות ב-FLS
- FieldPermissions דרך REST — בלי FLS שדות חדשים לא נראים, גם לא לאדמין

הייבוא של auth/client נעשה עצל (lazy, PEP 562) כדי שניתן יהיה לייבא את
הגנרטורים (יצירת XML טהורה) בלי למשוך את ערימת ה-auth (`jwt`/`requests`).
כך validate/בדיקות/CI רצים offline בלי תלות ב-org.
"""

__all__ = ["load_config", "jwt_login", "SfClient"]


def __getattr__(name):
    if name in ("load_config", "jwt_login"):
        from . import auth
        return getattr(auth, name)
    if name == "SfClient":
        from .client import SfClient
        return SfClient
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
