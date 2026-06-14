"""
sftools.generators.quickactions — מחולל Quick Actions (כפתורים אמיתיים).

Quick Action מסוג Update = כפתור בראש הרשומה שמעדכן שדות ברשומה.
אצלנו: הכפתור מציב true בשדה ה-Checkbox (או קוד סטטוס) — והזרימות הקיימות
(after_save) ממשיכות לעבוד בדיוק כמו קודם, בלי שינוי.

פרטים טכניים:
- שם מלא של Action על אובייקט: Object__c.Action_Name (גם בקובץ וגם ב-package.xml)
- ערכים קבועים מוגדרים ב-fieldOverrides עם formula ("true", "4"...)
- המשתמש עדיין רואה פאנל קטן עם Save — זו ההתנהגות של Update Action
- כדי שהכפתור יופיע בעמוד הרשומה ב-Lightning צריך platformActionList
  ב-Layout — ראו generators/layouts.py
"""

from xml.sax.saxutils import escape

from ..deploy import package_xml


def quick_action_xml(spec):
    """spec: {"object", "name", "label", "set": {Field__c: formula-string}}"""
    overrides = "\n".join(
        f"""    <fieldOverrides>
        <field>{field}</field>
        <formula>{escape(str(formula))}</formula>
    </fieldOverrides>"""
        for field, formula in spec["set"].items()
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<QuickAction xmlns="http://soap.sforce.com/2006/04/metadata">
{overrides}
    <label>{escape(spec["label"])}</label>
    <optionsCreateFeedItem>false</optionsCreateFeedItem>
    <quickActionLayout>
        <layoutSectionStyle>TwoColumnsLeftToRight</layoutSectionStyle>
        <quickActionLayoutColumns/>
        <quickActionLayoutColumns/>
    </quickActionLayout>
    <type>Update</type>
</QuickAction>"""


def build_actions_package(specs, api_version="60.0"):
    """מחזיר dict קבצים ל-deploy_and_wait."""
    files = {}
    members = []
    for spec in specs:
        full = f"{spec['object']}.{spec['name']}"
        members.append(full)
        files[f"quickActions/{full}.quickAction"] = quick_action_xml(spec)
    files["package.xml"] = package_xml({"QuickAction": sorted(members)}, api_version)
    return files
