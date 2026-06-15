"""
sftools.generators.layouts — מחולל Page Layouts.

שדה שנוצר דרך ה-API לא מתווסף ל-Layout אוטומטית (כמו ה-FLS!) —
לכן מסכי הרשומות לא מציגים את השדות החדשים עד שפורסים Layout מעודכן.

הפריסה מחליפה את ה-Layout הקיים (זיהוי השם הקיים נעשה ב-sf.py דרך Tooling,
כי שם ברירת המחדל נגזר מתווית האובייקט ויכול להיות בעברית).

related list של ישות-בת: relationshipName של שדה ה-Lookup + סיומת __r.
"""

from xml.sax.saxutils import escape


def _layout_items(fields):
    return "\n".join(
        f"""            <layoutItems>
                <behavior>{"Required" if f == "Name" else "Edit"}</behavior>
                <field>{f}</field>
            </layoutItems>"""
        for f in fields
    )


def _section(section):
    columns = "\n".join(
        f"""        <layoutColumns>
{_layout_items(col)}
        </layoutColumns>"""
        for col in section["columns"]
    )
    default_style = "TwoColumnsTopToBottom" if len(section["columns"]) > 1 else "OneColumn"
    style = section.get("style", default_style)
    return f"""    <layoutSections>
        <customLabel>true</customLabel>
        <detailHeading>true</detailHeading>
        <editHeading>true</editHeading>
        <label>{escape(section["label"])}</label>
{columns}
        <style>{style}</style>
    </layoutSections>"""


def _related_list(rl):
    fields = "\n".join(f"        <fields>{f}</fields>" for f in rl.get("fields", ["NAME"]))
    return f"""    <relatedLists>
{fields}
        <relatedList>{rl["name"]}</relatedList>
    </relatedLists>"""


# כפתורים סטנדרטיים שחייבים להופיע ב-platformActionList ברגע שמתאימים אותו —
# אחרת Edit/Delete נעלמים מעמוד הרשומה
_STANDARD_ACTIONS = ["Edit", "Delete", "Clone", "ChangeOwnerOne", "PrintableView"]


def _platform_actions(action_names):
    """action_names: שמות מלאים של Quick Actions (Object__c.Action).
    הכפתורים המותאמים ראשונים, אחריהם הסטנדרטיים."""
    items = []
    order = 0
    for name in action_names:
        items.append(f"""        <platformActionListItems>
            <actionName>{name}</actionName>
            <actionType>QuickAction</actionType>
            <sortOrder>{order}</sortOrder>
        </platformActionListItems>""")
        order += 1
    for name in _STANDARD_ACTIONS:
        items.append(f"""        <platformActionListItems>
            <actionName>{name}</actionName>
            <actionType>StandardButton</actionType>
            <sortOrder>{order}</sortOrder>
        </platformActionListItems>""")
        order += 1
    body = "\n".join(items)
    return f"""    <platformActionList>
        <actionListContext>Record</actionListContext>
{body}
    </platformActionList>"""


def layout_xml(spec):
    """spec: {"object", "sections": [{"label", "columns": [[field...], ...]}],
    "related_lists": [{"name": "Child_Rel__r", "fields": [...]}],
    "actions": ["Object__c.Action_Name", ...]}  ← Quick Actions בראש הרשומה"""
    sections = "\n".join(_section(s) for s in spec["sections"])
    parts = [sections]
    if spec.get("actions"):
        parts.append(_platform_actions(spec["actions"]))
    related = "\n".join(_related_list(r) for r in spec.get("related_lists", []))
    if related:
        parts.append(related)
    body = "\n".join(parts)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Layout xmlns="http://soap.sforce.com/2006/04/metadata">
{body}
</Layout>"""
