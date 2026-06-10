"""
sftools.generators.flows — מחולל XML ל-Record-Triggered Flows.

נתמך כרגע: זרימות ולידציה (before_save + decision + customError).
קלט: dict-ים דקלרטיביים (ראו FLOW_SPEC_EXAMPLE).

לקחים מוטמעים:
- traversal של Lookup לפי שם השדה: RequestId__c → RequestId__r (לא relationshipName!)
- Picklist משווים לערך הטקסט (stringValue), לא לקוד מספרי
- conditionLogic תומך ב-"and" / "or" / ביטוי כמו "1 AND (2 OR 3)"
- אם Deploy של Flow פעיל נכשל: Setup → Process Automation Settings →
  'Deploy processes and flows as active'
"""

from xml.sax.saxutils import escape

from ..deploy import package_xml

FLOW_SPEC_EXAMPLE = {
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


def _right_value(right):
    kind, val = right
    if kind == "string":
        return f"<stringValue>{escape(str(val))}</stringValue>"
    if kind == "number":
        return f"<numberValue>{float(val)}</numberValue>"
    if kind == "boolean":
        return f"<booleanValue>{str(val).lower()}</booleanValue>"
    if kind == "ref":
        return f"<elementReference>{val}</elementReference>"
    raise ValueError(f"סוג ערך לא נתמך: {kind}")


def validation_flow_xml(spec, api_version="60.0"):
    conditions_xml = "\n".join(
        f"""            <conditions>
                <leftValueReference>{left}</leftValueReference>
                <operator>{op}</operator>
                <rightValue>
                    {_right_value(right)}
                </rightValue>
            </conditions>"""
        for (left, op, right) in spec["conditions"]
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
    <apiVersion>{api_version}</apiVersion>
    <description>{escape(spec["label"])}</description>
    <label>{escape(spec["label"])}</label>
    <processType>AutoLaunchedFlow</processType>
    <start>
        <locationX>176</locationX>
        <locationY>48</locationY>
        <connector>
            <targetReference>Check_Conditions</targetReference>
        </connector>
        <object>{spec["object"]}</object>
        <recordTriggerType>{spec.get("trigger", "CreateAndUpdate")}</recordTriggerType>
        <triggerType>RecordBeforeSave</triggerType>
    </start>
    <decisions>
        <name>Check_Conditions</name>
        <label>בדיקת תנאים</label>
        <locationX>176</locationX>
        <locationY>168</locationY>
        <defaultConnectorLabel>תקין</defaultConnectorLabel>
        <rules>
            <name>Violation</name>
            <conditionLogic>{escape(spec["logic"])}</conditionLogic>
{conditions_xml}
            <connector>
                <targetReference>Raise_Error</targetReference>
            </connector>
            <label>הפרה</label>
        </rules>
    </decisions>
    <customErrors>
        <name>Raise_Error</name>
        <label>שגיאת ולידציה</label>
        <locationX>176</locationX>
        <locationY>288</locationY>
        <customErrorMessages>
            <errorMessage>{escape(spec["error"])}</errorMessage>
            <isFieldError>false</isFieldError>
        </customErrorMessages>
    </customErrors>
    <status>Active</status>
</Flow>"""


def build_flows_package(flow_specs, api_version="60.0"):
    """מחזיר dict קבצים ל-deploy_and_wait."""
    files = {"package.xml": package_xml({"Flow": [f["name"] for f in flow_specs]}, api_version)}
    for spec in flow_specs:
        files[f"flows/{spec['name']}.flow"] = validation_flow_xml(spec, api_version)
    return files


def verify_flows(client, flow_names, verbose=True):
    """בודק דרך Tooling שכל ה-Flows קיימים ופעילים. מחזיר True/False."""
    names = ",".join(f"'{n}'" for n in flow_names)
    found = {rec["DeveloperName"]: rec for rec in client.tooling_query(
        f"SELECT DeveloperName, ActiveVersionId FROM FlowDefinition WHERE DeveloperName IN ({names})")}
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
