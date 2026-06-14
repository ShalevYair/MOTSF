"""
sftools — ערכת כלים גנרית לניהול Salesforce דרך API.

נבנתה מתוך הלקחים של פרויקט MOTSF:
- Metadata Deploy API (ZIP/SOAP) — הדרך האמינה ליצירת מטאדאטה (שדות, Flows, Tabs)
- Tooling API — הדרך לראות מה באמת קיים, בלי תלות ב-FLS
- FieldPermissions דרך REST — בלי FLS שדות חדשים לא נראים, גם לא לאדמין
"""

from .auth import load_config, jwt_login
from .client import SfClient
