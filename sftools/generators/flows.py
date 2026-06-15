"""
sftools.generators.flows — מחולל XML ל-Record-Triggered Flows.

שני סוגים נתמכים:
1. ולידציה (kind="validation") — before_save + decision + customError
2. פעולה (kind="action")     — after_save + decision + יצירת רשומות לוג + עדכון הרשומה
   (הדפוס של "כפתור": תנאי כניסה על Checkbox, איפוס הכפתור בסוף מונע לולאה)

לקחים מוטמעים:
- traversal של Lookup לפי שם השדה: RequestId__c → RequestId__r (לא relationshipName!)
- Picklist משווים לערך הטקסט (stringValue), לא לקוד מספרי
- conditionLogic תומך ב-"and" / "or" / ביטוי כמו "1 AND (2 OR 3)"
- אלמנטים בקובץ Flow חייבים להופיע בסדר אלפביתי (כמו ב-retrieve של sfdx)
- אם Deploy של Flow פעיל נכשל: Setup → Process Automation Settings →
  'Deploy processes and flows as active'
"""

from xml.sax.saxutils import escape

from ..deploy import package_xml

VALIDATION_SPEC_EXAMPLE = {
    "kind": "validation",
    "name": "Validate_Something",        # שם API
    "label": "ולידציה: משהו",
    "object": "Request__c",
    "trigger": "CreateAndUpdate",        # או Create / Update
    "conditions": [
        # (leftValueReference, operator, (kind, value))
        # kind: string / number / boolean / ref
        ("$Record.StatusCd__c", "EqualTo", ("number", 2)),
    ],
    "logic": "and",                      # או "1 AND (2 OR 3)"
    "error": "הודעת השגיאה למשתמש",
}

ACTION_SPEC_EXAMPLE = {
    "kind": "action",
    "name": "Submit_Request",
    "label": "הגשת בקשה",
    "object": "Request__c",
    "trigger": "Update",
    "conditions": [("$Record.SubmitButton__c", "EqualTo", ("boolean", True))],
    "logic": "and",
    "creates": [  # רשומות לוג שנוצרות, לפי הסדר
        {"object": "RequestLog__c",
         "fields": {"RequestId__c": ("ref", "$Record.Id"),
                    "RequestStatusCd__c": ("number", 2),
                    "RequestStatusDate__c": ("ref", "$Flow.CurrentDateTime")}},
    ],
    "updates": {  # עדכון הרשומה המפעילה (כולל איפוס הכפתור!)
        "StatusCd__c": ("number", 3),
        "SubmitButton__c": ("boolean", False),
    },
    "skipped": ["send_notification — ממתין להחלטה על תבניות מייל"],
}


def _value_xml(value):
    kind, val = value
    if kind == "string":
        return f"<stringValue>{escape(str(val))}</stringValue>"
    if kind == "number":
        n = float(val)
        return f"<numberValue>{int(n) if n == int(n) else n}</numberValue>"
    if kind == "boolean":
        return f"<booleanValue>{str(val).lower()}</booleanValue>"
    if kind == "ref":
        return f"<elementReference>{val}</elementReference>"
    raise ValueError(f"סוג ערך לא נתמך: {kind}")


def _conditions_xml(conditions):
    return "\n".join(
        f"""            <conditions>
                <leftValueReference>{left}</leftValueReference>
                <operator>{op}</operator>
                <rightValue>
                    {_value_xml(right)}
                </rightValue>
            </conditions>"""
        for (left, op, right) in conditions
    )


def _decision_xml(spec, target_reference, rule_name="Conditions_Met",
                  rule_label="התנאים מתקיימים", default_label="לא רלוונטי"):
    return f"""    <decisions>
        <name>Check_Conditions</name>
        <label>בדיקת תנאים</label>
        <locationX>176</locationX>
        <locationY>168</locationY>
        <defaultConnectorLabel>{default_label}</defaultConnectorLabel>
        <rules>
            <name>{rule_name}</name>
            <conditionLogic>{escape(spec["logic"])}</conditionLogic>
{_conditions_xml(spec["conditions"])}
            <connector>
                <targetReference>{target_reference}</targetReference>
            </connector>
            <label>{rule_label}</label>
        </rules>
    </decisions>"""


def _start_xml(spec, trigger_type, target_reference):
    return f"""    <start>
        <locationX>176</locationX>
        <locationY>48</locationY>
        <connector>
            <targetReference>{target_reference}</targetReference>
        </connector>
        <object>{spec["object"]}</object>
        <recordTriggerType>{spec.get("trigger", "CreateAndUpdate")}</recordTriggerType>
        <triggerType>{trigger_type}</triggerType>
    </start>"""


def validation_flow_xml(spec, api_version="60.0"):
    """before_save → decision → customError. סדר אלמנטים: אלפביתי."""
    custom_errors = f"""    <customErrors>
        <name>Raise_Error</name>
        <label>שגיאת ולידציה</label>
        <locationX>176</locationX>
        <locationY>288</locationY>
        <customErrorMessages>
            <errorMessage>{escape(spec["error"])}</errorMessage>
            <isFieldError>false</isFieldError>
        </customErrorMessages>
    </customErrors>"""

    parts = [
        f"    <apiVersion>{api_version}</apiVersion>",
        custom_errors,
        _decision_xml(spec, "Raise_Error",
                      rule_name="Violation", rule_label="הפרה", default_label="תקין"),
        f"    <description>{escape(spec['label'])}</description>",
        f"    <label>{escape(spec['label'])}</label>",
        "    <processType>AutoLaunchedFlow</processType>",
        _start_xml(spec, "RecordBeforeSave", "Check_Conditions"),
        "    <status>Active</status>",
    ]
    body = "\n".join(parts)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
{body}
</Flow>"""


def action_flow_xml(spec, api_version="60.0"):
    """after_save → decision → recordCreates (לוגים) → recordUpdates (הרשומה).
    סדר אלמנטים: אלפביתי (customErrors אין כאן)."""
    creates = spec.get("creates", [])
    updates = spec.get("updates", {})

    # שרשרת האלמנטים: Create_1 → Create_2 → ... → Update_Record
    chain = [f"Create_{i+1}" for i in range(len(creates))]
    if updates:
        chain.append("Update_Record")
    if not chain:
        raise ValueError(f"{spec['name']}: זרימת פעולה ללא creates וללא updates")

    record_creates_xml = []
    for i, create in enumerate(creates):
        name = f"Create_{i+1}"
        next_ref = chain[i + 1] if i + 1 < len(chain) else None
        connector = (
            f"\n        <connector>\n            <targetReference>{next_ref}</targetReference>"
            "\n        </connector>" if next_ref else "")
        assignments = "\n".join(
            f"""        <inputAssignments>
            <field>{field}</field>
            <value>
                {_value_xml(value)}
            </value>
        </inputAssignments>"""
            for field, value in create["fields"].items()
        )
        record_creates_xml.append(f"""    <recordCreates>
        <name>{name}</name>
        <label>יצירת {create["object"]}</label>
        <locationX>176</locationX>
        <locationY>{288 + i * 120}</locationY>{connector}
{assignments}
        <object>{create["object"]}</object>
    </recordCreates>""")

    record_updates_xml = ""
    if updates:
        assignments = "\n".join(
            f"""        <inputAssignments>
            <field>{field}</field>
            <value>
                {_value_xml(value)}
            </value>
        </inputAssignments>"""
            for field, value in updates.items()
        )
        record_updates_xml = f"""    <recordUpdates>
        <name>Update_Record</name>
        <label>עדכון הרשומה</label>
        <locationX>176</locationX>
        <locationY>{288 + len(creates) * 120}</locationY>
        <filterLogic>and</filterLogic>
        <filters>
            <field>Id</field>
            <operator>EqualTo</operator>
            <value>
                <elementReference>$Record.Id</elementReference>
            </value>
        </filters>
{assignments}
        <object>{spec["object"]}</object>
    </recordUpdates>"""

    parts = [
        f"    <apiVersion>{api_version}</apiVersion>",
        _decision_xml(spec, chain[0]),
        f"    <description>{escape(spec['label'])}</description>",
        f"    <label>{escape(spec['label'])}</label>",
        "    <processType>AutoLaunchedFlow</processType>",
    ]
    parts += record_creates_xml
    if record_updates_xml:
        parts.append(record_updates_xml)
    parts += [
        _start_xml(spec, "RecordAfterSave", "Check_Conditions"),
        "    <status>Active</status>",
    ]
    body = "\n".join(parts)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
{body}
</Flow>"""


def flow_xml(spec, api_version="60.0"):
    kind = spec.get("kind", "validation")
    if kind == "validation":
        return validation_flow_xml(spec, api_version)
    if kind == "action":
        return action_flow_xml(spec, api_version)
    raise ValueError(f"סוג זרימה לא נתמך: {kind}")


def build_flows_package(flow_specs, api_version="60.0"):
    """מחזיר dict קבצים ל-deploy_and_wait."""
    files = {"package.xml": package_xml({"Flow": [f["name"] for f in flow_specs]}, api_version)}
    for spec in flow_specs:
        files[f"flows/{spec['name']}.flow"] = flow_xml(spec, api_version)
    return files


def verify_flows(client, flow_names, verbose=True):
    """בודק דרך Tooling שכל ה-Flows קיימים ופעילים. מחזיר True/False."""
    names = ",".join(f"'{n}'" for n in flow_names)
    found = {rec["DeveloperName"]: rec for rec in client.tooling_query(
        "SELECT DeveloperName, ActiveVersionId FROM FlowDefinition "
        f"WHERE DeveloperName IN ({names})")}
    all_ok = True
    for n in flow_names:
        rec = found.get(n)
        if not rec:
            if verbose:
                print(f"  ❌ {n:<50} לא קיים")
            all_ok = False
        elif rec.get("ActiveVersionId"):
            if verbose:
                print(f"  ✅ {n:<50} פעיל")
        else:
            if verbose:
                print(f"  ⚠️  {n:<50} קיים אך לא פעיל (Draft)")
            all_ok = False
    return all_ok
