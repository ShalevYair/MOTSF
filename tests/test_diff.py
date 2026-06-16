"""
בדיקות offline ללוגיקת ה-drift של `sf.py diff` (R6).
הפונקציות field_drift / flow_drift / diff_in_sync טהורות — נבדקות בלי org,
עם מלאי ממוקא (כמו שמחזיר inventory.real_fields ו-FlowDefinition).
"""

from sftools import commands


# --- field_drift ---------------------------------------------------------

FIELDS = [
    {"object": "Request__c", "name": "Status__c"},
    {"object": "Request__c", "name": "Amount__c"},
    {"object": "License__c", "name": "Expiry__c"},
]


def test_field_drift_all_present():
    inv = {"Request__c": {"Status__c", "Amount__c", "Other__c"},
           "License__c": {"Expiry__c"}}
    d = commands.field_drift(FIELDS, inv)
    assert d["Request__c"]["missing"] == []
    assert d["Request__c"]["present"] == ["Amount__c", "Status__c"]
    assert d["License__c"]["missing"] == []


def test_field_drift_some_missing():
    inv = {"Request__c": {"Status__c"}, "License__c": {"Expiry__c"}}
    d = commands.field_drift(FIELDS, inv)
    assert d["Request__c"]["missing"] == ["Amount__c"]
    assert d["Request__c"]["present"] == ["Status__c"]


def test_field_drift_object_missing():
    inv = {"Request__c": {"Status__c", "Amount__c"}, "License__c": None}
    d = commands.field_drift(FIELDS, inv)
    assert d["License__c"]["object_missing"] is True
    assert d["License__c"]["missing"] == ["Expiry__c"]


def test_field_drift_ignores_org_only_fields():
    """fields.json מלאי חלקי — שדות שקיימים ב-org אך לא ב-JSON לא נחשבים drift."""
    inv = {"Request__c": {"Status__c", "Amount__c", "Z1__c", "Z2__c"},
           "License__c": {"Expiry__c"}}
    d = commands.field_drift(FIELDS, inv)
    assert d["Request__c"]["missing"] == []  # אין "org-only" ברשימת ה-missing


# --- flow_drift ----------------------------------------------------------

FLOWS = [{"name": "Submit_Request"}, {"name": "Approve_License"}, {"name": "Notify"}]


def test_flow_drift_split():
    org = {"Submit_Request": True, "Approve_License": False}  # Notify חסרה
    d = commands.flow_drift(FLOWS, org)
    assert d["present"] == ["Submit_Request"]
    assert d["inactive"] == ["Approve_License"]
    assert d["missing"] == ["Notify"]


def test_flow_drift_all_active():
    org = {"Submit_Request": True, "Approve_License": True, "Notify": True}
    d = commands.flow_drift(FLOWS, org)
    assert d["missing"] == [] and d["inactive"] == []
    assert len(d["present"]) == 3


# --- diff_in_sync --------------------------------------------------------

def test_diff_in_sync_true_when_clean():
    fdrift = {"Request__c": {"object_missing": False, "missing": [], "present": ["Status__c"]}}
    flodrift = {"missing": [], "inactive": [], "present": ["Submit_Request"]}
    assert commands.diff_in_sync(fdrift, flodrift) is True


def test_diff_in_sync_false_on_missing_field():
    fdrift = {"Request__c": {"object_missing": False, "missing": ["Amount__c"], "present": []}}
    flodrift = {"missing": [], "inactive": [], "present": []}
    assert commands.diff_in_sync(fdrift, flodrift) is False


def test_diff_in_sync_false_on_inactive_flow():
    fdrift = {"Request__c": {"object_missing": False, "missing": [], "present": ["Status__c"]}}
    flodrift = {"missing": [], "inactive": ["Approve_License"], "present": []}
    assert commands.diff_in_sync(fdrift, flodrift) is False


# --- cmd_diff wiring (with a fake client) --------------------------------

class _FakeClient:
    """client ממוקא: עונה ל-tooling_query לפי תוכן השאילתה (EntityDefinition /
    CustomField / FlowDefinition) — בלי רשת, בלי org."""

    def __init__(self, fields_by_obj, active_flows):
        self._fields = fields_by_obj      # {obj: [field developer names without __c]}
        self._active = active_flows       # set(flow DeveloperName) שיש להם גרסה פעילה

    def tooling_query(self, query):
        if "FROM EntityDefinition" in query:
            obj = query.split("QualifiedApiName = '")[1].split("'")[0]
            return [{"DurableId": f"DID_{obj}"}] if obj in self._fields else []
        if "FROM CustomField" in query:
            did = query.split("TableEnumOrId = '")[1].split("'")[0]
            obj = did.replace("DID_", "")
            return [{"DeveloperName": f} for f in self._fields.get(obj, [])]
        if "FROM FlowDefinition" in query:
            return [{"DeveloperName": n, "ActiveVersionId": ("AV" if n in self._active else None)}
                    for n in self._active]
        return []


def _project(tmp_path):
    import json
    (tmp_path / "project.json").write_text(
        json.dumps({"name": "T", "objects": ["Request__c"]}), encoding="utf-8")
    (tmp_path / "fields.json").write_text(json.dumps([
        {"object": "Request__c", "name": "Status__c", "type": "Checkbox"},
        {"object": "Request__c", "name": "Amount__c", "type": "Checkbox"},
    ]), encoding="utf-8")
    (tmp_path / "flows_validations.json").write_text(json.dumps([
        {"name": "Submit_Request", "object": "Request__c", "kind": "validation",
         "label": "x", "error": "e",
         "conditions": [["$Record.Status__c", "EqualTo", ["bool", "true"]]]}
    ]), encoding="utf-8")
    return commands.load_project(tmp_path)


def test_cmd_diff_in_sync(tmp_path, capsys):
    project = _project(tmp_path)
    client = _FakeClient({"Request__c": ["Status", "Amount"]}, {"Submit_Request"})
    assert commands.cmd_diff(client, project) is True
    assert "אין drift" in capsys.readouterr().out


def test_cmd_diff_reports_drift(tmp_path, capsys):
    project = _project(tmp_path)
    client = _FakeClient({"Request__c": ["Status"]}, set())  # Amount__c חסר, הזרימה חסרה
    assert commands.cmd_diff(client, project) is False
    out = capsys.readouterr().out
    assert "Amount__c" in out
    assert "Submit_Request" in out
