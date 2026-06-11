"""שולף מה-org את ה-Metadata הפעיל של Submit_Request ומדפיס את Create_1."""
import json
from pathlib import Path
from sftools import load_config, jwt_login, SfClient

cfg = load_config(Path(__file__).parent)
url, tok = jwt_login(cfg)
c = SfClient(url, tok)

recs = c.tooling_query(
    "SELECT ActiveVersionId FROM FlowDefinition WHERE DeveloperName = 'Submit_Request'")
ver_id = recs[0]["ActiveVersionId"]
import requests
r = requests.get(f"{c.api}/tooling/sobjects/Flow/{ver_id}", headers=c.headers, timeout=30)
meta = r.json()["Metadata"]
for rc in meta.get("recordCreates", []):
    print(f"\n=== {rc['name']} ({rc['object']}) ===")
    print(json.dumps(rc.get("inputAssignments"), ensure_ascii=False, indent=2))
