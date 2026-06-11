"""
sftools.inventory — מה באמת קיים ב-org.

הלקח המרכזי: describe של REST מסתיר שדות שאין עליהם FLS למשתמש.
Tooling API מציג הכל — לכן כל בדיקת "האם השדה קיים" חייבת לעבור כאן.
"""


def real_fields(client, objects):
    """מחזיר {Object__c: set(Field__c)} לפי Tooling API.
    ערך None = הישות לא קיימת בכלל."""
    inventory = {}
    for obj in objects:
        ents = client.tooling_query(
            f"SELECT DurableId FROM EntityDefinition WHERE QualifiedApiName = '{obj}'")
        if not ents:
            inventory[obj] = None
            continue
        fields = client.tooling_query(
            f"SELECT DeveloperName FROM CustomField WHERE TableEnumOrId = '{ents[0]['DurableId']}'")
        inventory[obj] = {f["DeveloperName"] + "__c" for f in fields}
    return inventory


def field_types(client, object_name):
    """מחזיר {Field__c: DataType} לישות נתונה דרך Tooling API."""
    ents = client.tooling_query(
        f"SELECT DurableId FROM EntityDefinition WHERE QualifiedApiName = '{object_name}'")
    if not ents:
        return {}
    fields = client.tooling_query(
        f"SELECT DeveloperName, DataType FROM CustomField WHERE TableEnumOrId = '{ents[0]['DurableId']}'")
    return {f["DeveloperName"] + "__c": f["DataType"] for f in fields}


def visible_fields(client, sobject):
    """השדות שנראים דרך describe (כלומר: יש עליהם FLS למשתמש הנוכחי)."""
    desc = client.describe(sobject)
    if desc is None:
        return None
    return {f["name"] for f in desc.get("fields", [])}


def fls_gaps(client, objects):
    """משווה Tooling מול describe — מחזיר {Object__c: set(שדות קיימים אך מוסתרים)}."""
    gaps = {}
    inv = real_fields(client, objects)
    for obj, fields in inv.items():
        if fields is None:
            continue
        visible = visible_fields(client, obj) or set()
        hidden = fields - visible
        if hidden:
            gaps[obj] = hidden
    return gaps
