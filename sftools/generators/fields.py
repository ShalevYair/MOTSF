"""
sftools.generators.fields — מחולל XML לשדות, לכל סוגי השדות.

קלט: רשימת dict-ים של שדות (ראו FIELD_SPEC_EXAMPLE).
פלט: dict קבצים מוכן ל-deploy (package.xml + objects/*.object).

Deploy של .object שמכיל רק <fields> ממזג — לא מוחק שדות קיימים,
ושדה קיים מתעדכן לפי ה-XML.
"""

from xml.sax.saxutils import escape

from ..deploy import package_xml

FIELD_SPEC_EXAMPLE = {
    "object": "Request__c",       # שם ה-API של הישות
    "name": "LicenseId__c",       # שם ה-API של השדה
    "label": "מספר רישיון",
    "type": "Lookup",             # ראו SUPPORTED_TYPES
    # לפי הסוג:
    "reference_to": "License__c",         # Lookup
    "relationship_name": "Request_LicenseId",  # Lookup
    "required": False,
    "length": 50,                 # Text
    "picklist_values": ["א", "ב"],  # Picklist
    "precision": 18, "scale": 0,  # Number
    "default": False,             # Checkbox
    "visible_lines": 3,           # LongTextArea
}

SUPPORTED_TYPES = ("Text", "LongTextArea", "Picklist", "Number", "Email",
                   "Phone", "Date", "DateTime", "Checkbox", "Lookup", "Url")


def field_xml(spec):
    """XML של שדה בודד (בלוק <fields>) בתוך קובץ .object."""
    name = spec["name"]
    label = escape(spec["label"])
    ftype = spec["type"]
    required = spec.get("required", False)
    parts = [f"        <fullName>{name}</fullName>",
             f"        <label>{label}</label>",
             f"        <type>{ftype}</type>"]

    if ftype == "Lookup":
        default_rn = name.replace("__c", "").replace("Id", "") + "r"
        rn = spec.get("relationship_name", default_rn)[:40].rstrip("_")
        parts += [
            f"        <referenceTo>{spec['reference_to']}</referenceTo>",
            f"        <relationshipLabel>{label}</relationshipLabel>",
            f"        <relationshipName>{rn}</relationshipName>",
            "        <deleteConstraint>SetNull</deleteConstraint>",
            f"        <required>{str(required).lower()}</required>",
        ]
    elif ftype == "Checkbox":
        default = spec.get("default", False)
        parts += [f"        <defaultValue>{str(default).lower()}</defaultValue>"]
        # Checkbox לא תומך ב-required
    elif ftype == "Text":
        parts += [
            f"        <length>{spec.get('length', 255)}</length>",
            f"        <required>{str(required).lower()}</required>",
        ]
    elif ftype == "LongTextArea":
        parts += [
            f"        <length>{spec.get('length', 32768)}</length>",
            f"        <visibleLines>{spec.get('visible_lines', 3)}</visibleLines>",
        ]
    elif ftype == "Number":
        if spec.get("default") is not None:
            parts += [f"        <defaultValue>{spec['default']}</defaultValue>"]
        parts += [
            f"        <precision>{spec.get('precision', 18)}</precision>",
            f"        <scale>{spec.get('scale', 0)}</scale>",
            f"        <required>{str(required).lower()}</required>",
        ]
    elif ftype == "Picklist":
        values = "\n".join(
            f"""                <value>
                    <fullName>{escape(v)}</fullName>
                    <default>false</default>
                    <label>{escape(v)}</label>
                </value>"""
            for v in spec.get("picklist_values") or spec.get("values", []))
        parts += [
            f"""        <valueSet>
            <restricted>true</restricted>
            <valueSetDefinition>
                <sorted>false</sorted>
{values}
            </valueSetDefinition>
        </valueSet>""",
            f"        <required>{str(required).lower()}</required>",
        ]
    elif ftype in ("Email", "Phone", "Date", "DateTime", "Url"):
        parts += [f"        <required>{str(required).lower()}</required>"]
    else:
        raise ValueError(f"סוג שדה לא נתמך: {ftype}")

    body = "\n".join(parts)
    return f"    <fields>\n{body}\n    </fields>"


def build_fields_package(field_specs, api_version="60.0"):
    """מחזיר dict קבצים ל-deploy_and_wait: שדות מקובצים לפי ישות.

    חשוב: ב-package.xml רושמים CustomField (Obj.Field) ולא CustomObject —
    רישום CustomObject עם קובץ שמכיל רק שדות גורם ל:
    'Must specify a non-empty label for the CustomObject'."""
    by_obj = {}
    for spec in field_specs:
        by_obj.setdefault(spec["object"], []).append(field_xml(spec))

    members = sorted(f"{s['object']}.{s['name']}" for s in field_specs)
    files = {"package.xml": package_xml({"CustomField": members}, api_version)}
    for obj, blocks in by_obj.items():
        fields_block = "\n".join(blocks)
        files[f"objects/{obj}.object"] = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">
{fields_block}
</CustomObject>"""
    return files
