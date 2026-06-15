"""שולף מה-org את ה-Metadata הפעיל של Submit_Request ומדפיס את Create_1.

נמצא ב-legacy/ — מריצים מכל מקום; השורש (sftools + Agentic.txt) מתווסף ל-path."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sftools import load_config, jwt_login, SfClient  # noqa: E402

cfg = load_config(ROOT)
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
