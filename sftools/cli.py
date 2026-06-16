"""
sftools.cli — נקודת הכניסה הדקה ל-CLI: פענוח ארגומנטים + dispatch.

מימוש הפקודות עצמן יושב ב-`sftools.commands` (הופרד כדי שנקודת הכניסה תישאר
דקה והקוד הטהור/offline יהיה נוח לבדיקה). המודול הזה מייצא מחדש את השמות
הציבוריים מ-`commands` לשם תאימות לאחור (`from sftools import cli` ואז
`cli.cmd_validate` / `cli.load_project` וכו').

נקודות כניסה: console-script `sf` (אחרי `pip install -e .`) או `python sf.py`
(shim תאימות בשורש). שתיהן קוראות ל-`main()` כאן.

שימוש:
  python sf.py inspect              # מה קיים, ואילו שדות מוסתרים על ידי FLS
  python sf.py fields               # פריסת שדות חסרים + FLS + אימות
  python sf.py flows                # פריסת זרימות הולידציה + אימות
  python sf.py setup                # bootstrap: כל הצעדים מ-JSON בפקודה אחת
  python sf.py validate             # dry-run offline (בלי org) — מאמת XML
  python sf.py all                  # fields ואז flows
  python sf.py --project projects/אחר fields
"""

import argparse
import sys

# ייצוא מחדש לשם תאימות לאחור — קוד/בדיקות שמייבאים `from sftools import cli`
# ממשיכים לגשת ל-cli.cmd_*, cli.load_project, cli.setup_steps וכו'.
from sftools.commands import (  # noqa: F401
    COMMANDS,
    RETRIEVE_EXAMPLES,
    SETUP_SEQUENCE,
    api_version,
    cmd_actions,
    cmd_dashboard,
    cmd_debug_fields,
    cmd_diff,
    cmd_fields,
    cmd_flows,
    cmd_home,
    cmd_inspect,
    cmd_layouts,
    cmd_objects,
    cmd_retrieve,
    cmd_seed,
    cmd_setup,
    cmd_test,
    cmd_validate,
    diff_in_sync,
    field_drift,
    flow_drift,
    header,
    load_flow_specs,
    load_json,
    load_project,
    setup_steps,
)


def main():
    parser = argparse.ArgumentParser(description="כלי ניהול Salesforce דרך API")
    parser.add_argument("command", choices=list(COMMANDS) + ["all", "retrieve", "validate"])
    parser.add_argument("items", nargs="*",
                        help="ל-retrieve בלבד: Type:Member (למשל FlexiPage:MOTSF_Home)")
    parser.add_argument("--project", default="projects/motsf", help="תיקיית הגדרות הפרויקט")
    parser.add_argument("--out", default="retrieved", help="ל-retrieve: תיקיית פלט")
    args = parser.parse_args()

    project = load_project(args.project)

    # validate רץ offline — בלי jwt_login, בלי org. שימושי ל-CI ולבדיקה מקומית.
    if args.command == "validate":
        ok = cmd_validate(project)
        sys.exit(0 if ok else 1)

    from sftools import load_config, jwt_login, SfClient
    # load_config() ברירת מחדל ל-cwd (ואז ההורה) — מאתר server.key/Agentic.txt
    # מהתיקייה שממנה רצים. עובד גם כסקריפט (`python sf.py`) וגם כ-entry point (`sf`).
    cfg = load_config()
    instance_url, access_token = jwt_login(cfg)
    client = SfClient(instance_url, access_token, api_version=api_version(project))
    client._cfg = cfg  # נדרש לשיוך Permission Set למשתמש
    project["_cfg"] = cfg  # נדרש ל-dashboard (username)

    if args.command == "all":
        if cmd_fields(client, project):
            cmd_flows(client, project)
        else:
            print("\n⚠️  שלב השדות לא ירוק — flows לא הורץ.")
    elif args.command == "retrieve":
        cmd_retrieve(client, project, args.items, args.out)
    else:
        COMMANDS[args.command](client, project)


if __name__ == "__main__":
    main()
