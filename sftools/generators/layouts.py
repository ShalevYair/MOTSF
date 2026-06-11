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
    style = section.get("style", "TwoColumnsTopToBottom" if len(section["columns"]) > 1 else "OneColumn")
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


def layout_xml(spec):
    """spec: {"object", "sections": [{"label", "columns": [[field...], ...]}],
    "related_lists": [{"name": "Child_Rel__r", "fields": [...]}]}"""
    sections = "\n".join(_section(s) for s in spec["sections"])
    related = "\n".join(_related_list(r) for r in spec.get("related_lists", []))
    body = sections + ("\n" + related if related else "")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Layout xmlns="http://soap.sforce.com/2006/04/metadata">
{body}
</Layout>"""
