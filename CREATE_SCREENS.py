# ⚠️ שגיאות ידועות — לא נפתרו, כיוון זה ננטש:
#
# List Views:
#   - ניסינו עמודות בפורמטים: "Name", "STATUS__C", "REQUEST__C.NAME" — כולם נכשלו עם
#     FIELD_INTEGRITY_EXCEPTION: Could not resolve list view column
#   - הפורמט הנכון לא ברור מהתיעוד ומהניסויים
#
# Reports:
#   - שגיאת "Incomplete folder path" — Reports ב-Salesforce חייבים להיות בתוך folder
#     ולא ניתן ליצור folder ציבורי דרך Metadata API בקלות
#   - reportType כ-string גרם לשגיאת "deployed", כ-ReportType object גרם לשגיאת "baseObject"
#
# Dashboard:
#   - נוצר בהצלחה (ריצה ראשונה) אך ללא Reports תקינים הוא חסר תוכן
#
# Lightning App:
#   - נוצר בהצלחה
#
# ➡️  יש לבנות את המסכים ידנית דרך ממשק Salesforce, או לחקור גישה אחרת (LWC / Tooling API)

import jwt, time, requests, sys
from pathlib import Path
from simple_salesforce import Salesforce

FOLDER = Path(__file__).parent
KEY_FILE = FOLDER / "server.key"
CONFIG_FILE = FOLDER / "Agentic.txt"

# --- קריאת הקונפיג ---
lines = [l.strip() for l in CONFIG_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
cfg = {}
for i, l in enumerate(lines):
    low = l.lower()
    if low.startswith("base url"):
        cfg["base_url"] = l.split(":", 1)[1].strip().rstrip("/")
    elif "@" in l and "url" not in low:
        cfg["username"] = l
    elif low.startswith("consumer key"):
        cfg["consumer_key"] = lines[i + 1]
    elif low.startswith("consumer secret"):
        cfg["consumer_secret"] = lines[i + 1]

for req in ("base_url", "username", "consumer_key"):
    if not cfg.get(req):
        sys.exit(f"❌ לא נמצא בקובץ: {req}")

private_key = KEY_FILE.read_text()
print(f"➡️  Username: {cfg['username']}")
print(f"➡️  My Domain: {cfg['base_url']}")

ALREADY_EXISTS = ("already exists", "duplicate", "DUPLICATE_DEVELOPER_NAME", "DUPLICATE_VALUE")

def already_exists(err_str):
    return any(m.lower() in err_str.lower() for m in ALREADY_EXISTS)


# ---------------------------------------------------------------------------
# 1. List Views
# ---------------------------------------------------------------------------

REQUEST_COLUMNS = [
    "REQUEST__C.NAME", "REQUEST__C.STATUS__C", "REQUEST__C.REQUEST_TYPE_CD__C",
    "REQUEST__C.COMPANY_NAME__C", "REQUEST__C.APPLICANT_FIRST_NAME__C",
    "REQUEST__C.APPLICANT_LAST_NAME__C", "REQUEST__C.APPLICANT_EMAIL__C",
    "REQUEST__C.APPLICANT_PHONE_NUMBER__C", "REQUEST__C.IMPORTER_TYPE_CD__C",
    "REQUEST__C.IMPORTER_ENTITY_CD__C", "REQUEST__C.PERMIT_ID__C",
    "REQUEST__C.CREATEDDATE", "REQUEST__C.LASTMODIFIEDDATE",
]

PERMIT_COLUMNS = [
    "PERMIT__C.NAME", "PERMIT__C.STATUS__C", "PERMIT__C.COMPANY_NAME__C",
    "PERMIT__C.APPLICANT_FIRST_NAME__C", "PERMIT__C.APPLICANT_LAST_NAME__C",
    "PERMIT__C.APPLICANT_EMAIL__C", "PERMIT__C.IMPORTER_TYPE_CD__C",
    "PERMIT__C.IMPORTER_ENTITY_CD__C", "PERMIT__C.CREATE_DATE__C",
    "PERMIT__C.CREATEDDATE",
]

LIST_VIEWS = [
    {
        "fullName": "Request__c.ImportManagerAllRequests",
        "label": "כל הבקשות",
        "filterScope": "Everything",
        "columns": REQUEST_COLUMNS,
    },
    {
        "fullName": "Request__c.ImportManagerPendingRequests",
        "label": "בקשות ממתינות לטיפול שלי",
        "filterScope": "Everything",
        "columns": REQUEST_COLUMNS,
        "filters": [
            {"field": "REQUEST__C.STATUS__C", "operation": "equals",
             "value": "ממתינה לאישור מנהל,ממתינה להפקת רישיון"},
        ],
    },
    {
        "fullName": "Permit__c.ImportManagerAllPermits",
        "label": "כל הרישיונות",
        "filterScope": "Everything",
        "columns": PERMIT_COLUMNS,
    },
    {
        "fullName": "Permit__c.ImportManagerActivePermits",
        "label": "רישיונות פעילים",
        "filterScope": "Everything",
        "columns": PERMIT_COLUMNS,
        "filters": [
            {"field": "PERMIT__C.STATUS__C", "operation": "equals", "value": "פעיל"},
        ],
    },
]


def create_list_views(mdapi):
    print("\n" + "="*60)
    print("📋  יצירת List Views")
    print("="*60)
    success, failures = 0, []

    for lv in LIST_VIEWS:
        obj_name, lv_name = lv["fullName"].split(".")
        try:
            filters = []
            for f in lv.get("filters", []):
                filters.append(mdapi.ListViewFilter(
                    field=f["field"],
                    operation=mdapi.FilterOperation(f["operation"]),
                    value=f["value"],
                ))

            view = mdapi.ListView(
                fullName=lv["fullName"],
                label=lv["label"],
                filterScope=mdapi.FilterScope(lv["filterScope"]),
                columns=lv["columns"],
                filters=filters if filters else None,
            )
            mdapi.ListView.create(view)
            success += 1
        except Exception as e:
            if not already_exists(str(e)):
                failures.append((lv["fullName"], str(e)))

    print(f"\n  ✅ עברו: {success}  |  ❌ נכשלו: {len(failures)}")
    if failures:
        print("\n  כשלונות:")
        for name, err in failures:
            print(f"    ❌ {name}: {err}")


# ---------------------------------------------------------------------------
# 2. Reports
# ---------------------------------------------------------------------------

REPORTS = [
    {
        "fullName": "MOTSF_Requests_By_Status",
        "name": "בקשות לפי סטטוס",
        "baseObject": "Request__c",
        "format": "Summary",
        "groupingsDown": [{"field": "Status__c", "sortOrder": "Asc"}],
        "columns": ["Name", "Status__c", "RequestTypeCd__c", "CompanyName__c", "CreatedDate"],
    },
    {
        "fullName": "MOTSF_Pending_My_Action",
        "name": "בקשות ממתינות לטיפול שלי",
        "baseObject": "Request__c",
        "format": "Tabular",
        "filters": [
            {"column": "Status__c", "operator": "equals",
             "value": "ממתינה לאישור מנהל,ממתינה להפקת רישיון"},
        ],
        "columns": ["Name", "Status__c", "CompanyName__c",
                    "ApplicantFirstName__c", "ApplicantLastName__c", "CreatedDate"],
    },
    {
        "fullName": "MOTSF_Products_Near_Expiration",
        "name": "תוצרים קרובים לפקיעת תוקף",
        "baseObject": "PermitProduct__c",
        "format": "Tabular",
        "filters": [
            {"column": "ExpirationDate__c", "operator": "lessThan", "value": "NEXT_N_DAYS:30"},
            {"column": "Status__c", "operator": "equals", "value": "פעיל"},
        ],
        "columns": ["Name", "PermitId__c", "ProductCd__c",
                    "ManufacturerName__c", "ExpirationDate__c", "Status__c"],
    },
]


def create_reports(mdapi):
    print("\n" + "="*60)
    print("📊  יצירת Reports")
    print("="*60)
    success, failures = 0, []

    for r in REPORTS:
        try:
            columns = [mdapi.ReportColumn(field=c) for c in r["columns"]]

            groupings = []
            for g in r.get("groupingsDown", []):
                groupings.append(mdapi.ReportGrouping(
                    field=g["field"],
                    sortOrder=mdapi.SortOrder(g["sortOrder"]),
                    dateGranularity=mdapi.UserDateGranularity("None"),
                ))

            criteria = []
            for f in r.get("filters", []):
                criteria.append(mdapi.ReportFilterItem(
                    column=f["column"],
                    operator=mdapi.FilterOperation(f["operator"]),
                    value=f["value"],
                ))

            report = mdapi.Report(
                fullName=r["fullName"],
                name=r["name"],
                reportType=r["baseObject"],
                format=mdapi.ReportFormat(r["format"]),
                columns=columns,
                groupingsDown=groupings if groupings else None,
                filter=mdapi.ReportFilter(criteriaItems=criteria) if criteria else None,
                showDetails=True,
            )
            mdapi.Report.create(report)
            success += 1
        except Exception as e:
            if not already_exists(str(e)):
                failures.append((r["fullName"], str(e)))

    print(f"\n  ✅ עברו: {success}  |  ❌ נכשלו: {len(failures)}")
    if failures:
        print("\n  כשלונות:")
        for name, err in failures:
            print(f"    ❌ {name}: {err}")

    return [r["fullName"] for r in REPORTS]


# ---------------------------------------------------------------------------
# 3. Dashboard
# ---------------------------------------------------------------------------

def create_dashboard(mdapi, report_names):
    print("\n" + "="*60)
    print("📈  יצירת Dashboard")
    print("="*60)
    try:
        components = [
            mdapi.DashboardComponent(
                componentType=mdapi.DashboardComponentType("Metric"),
                header="בקשות לפי סטטוס",
                report=report_names[0],
                position=mdapi.DashboardComponentPosition(
                    columnIndex=0, rowIndex=0, colSpan=4, rowSpan=4,
                ),
            ),
            mdapi.DashboardComponent(
                componentType=mdapi.DashboardComponentType("Table"),
                header="ממתינות לטיפול שלי",
                report=report_names[1],
                position=mdapi.DashboardComponentPosition(
                    columnIndex=4, rowIndex=0, colSpan=8, rowSpan=4,
                ),
            ),
            mdapi.DashboardComponent(
                componentType=mdapi.DashboardComponentType("Table"),
                header="תוצרים קרובים לפקיעה",
                report=report_names[2],
                position=mdapi.DashboardComponentPosition(
                    columnIndex=0, rowIndex=4, colSpan=12, rowSpan=4,
                ),
            ),
        ]

        dash = mdapi.Dashboard(
            fullName="MOTSF_Import_Manager_Dashboard",
            title="דשבורד מנהלת תחום יבוא",
            backgroundEndColor="#FFFFFF",
            backgroundFadeDirection=mdapi.ChartBackgroundDirection("Diagonal"),
            backgroundStartColor="#FFFFFF",
            textColor="#000000",
            titleColor="#000000",
            titleSize=12,
            dashboardType=mdapi.DashboardType("SpecifiedUser"),
            components=components,
        )
        mdapi.Dashboard.create(dash)
        print(f"\n  ✅ Dashboard נוצר בהצלחה")
    except Exception as e:
        if not already_exists(str(e)):
            print(f"\n  ❌ Dashboard נכשל: {e}")
        else:
            print(f"\n  ✅ Dashboard כבר קיים")


# ---------------------------------------------------------------------------
# 4. Lightning App
# ---------------------------------------------------------------------------

def create_app(mdapi):
    print("\n" + "="*60)
    print("⚡  יצירת Lightning App")
    print("="*60)
    try:
        nav_items = [
            mdapi.AppMenuItem(name="Home",       type=mdapi.AppMenuItemType("Standard")),
            mdapi.AppMenuItem(name="Request__c",  type=mdapi.AppMenuItemType("Entity")),
            mdapi.AppMenuItem(name="Permit__c",   type=mdapi.AppMenuItemType("Entity")),
            mdapi.AppMenuItem(name="MOTSF_Import_Manager_Dashboard",
                              type=mdapi.AppMenuItemType("Dashboard")),
        ]

        app = mdapi.CustomApplication(
            fullName="MOTSF_Import_Manager",
            label="מנהלת תחום יבוא",
            description="מסך ראשי למנהלת תחום יבוא",
            formFactors=["Large"],
            isNavAutoTempTabsDisabled=False,
            isNavPersonalizationDisabled=False,
            navType=mdapi.NavType("Standard"),
            uiType=mdapi.UiType("Lightning"),
            appPreferences=mdapi.AppPreferences(
                enableCustomizeMyTabs=True,
                enableKeyboardShortcuts=True,
                enableListViewHover=True,
                enableListViewReskin=True,
                enablePathAssistant=True,
                progressIndicatorType=mdapi.ProgressIndicatorType("DefaultWizard"),
            ),
            tabs=["standard-home", "Request__c", "Permit__c",
                  "report-MOTSF_Import_Manager_Dashboard"],
        )
        mdapi.CustomApplication.create(app)
        print(f"\n  ✅ App נוצר בהצלחה")
    except Exception as e:
        if not already_exists(str(e)):
            print(f"\n  ❌ App נכשל: {e}")
        else:
            print(f"\n  ✅ App כבר קיים")


# ---------------------------------------------------------------------------
# הפעלה
# ---------------------------------------------------------------------------

def run(instance_url, access_token):
    sf = Salesforce(instance_url=instance_url, session_id=access_token)
    mdapi = sf.mdapi
    create_list_views(mdapi)
    report_names = create_reports(mdapi)
    create_dashboard(mdapi, report_names)
    create_app(mdapi)
    print("\n\n✅ סיום!")


for aud in ("https://test.salesforce.com", cfg["base_url"]):
    print(f"\n🔑 מנסה אימות (aud={aud}) ...")
    payload = {
        "iss": cfg["consumer_key"],
        "sub": cfg["username"],
        "aud": aud,
        "exp": int(time.time()) + 300,
    }
    assertion = jwt.encode(payload, private_key, algorithm="RS256")
    resp = requests.post(
        f"{cfg['base_url']}/services/oauth2/token",
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=30,
    )
    data = resp.json()

    if resp.status_code == 200:
        print("✅ התחברת בהצלחה!")
        print("   instance_url:", data.get("instance_url"))
        run(data["instance_url"], data["access_token"])
        sys.exit(0)

    err = data.get("error", "")
    print(f"❌ נכשל [{resp.status_code}]: {err} - {data.get('error_description')}")
    if err != "invalid_grant" or "audience" not in str(data.get("error_description", "")).lower():
        break

sys.exit(1)
