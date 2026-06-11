"""
sftools.generators.reports — מחולל Reports ו-Dashboards.

סוגים:
- Summary Report: ספירת רשומות מקובצות לפי שדה (לגרפים)
- Tabular Report: טבלה פשוטה
- Dashboard: עד 3 עמודות, כל component מפנה לדוח

פרטים טכניים:
- reportType: שם API של האובייקט (Request__c, RequestProduct__c...)
- תיקיות: ReportFolder + DashboardFolder בפריסה נפרדת (נדרשות לפני הדוחות)
- dashboardType=SpecifiedUser דורש runningUser (username מה-config)
- summary report עם groupingsDown + showDetails=false = ספירה לפי קבוצה
"""

from xml.sax.saxutils import escape

from ..deploy import package_xml


def report_folder_xml(name, label):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<ReportFolder xmlns="http://soap.sforce.com/2006/04/metadata">
    <accessType>Public</accessType>
    <name>{escape(label)}</name>
    <publicFolderAccess>ReadWrite</publicFolderAccess>
</ReportFolder>"""


def dashboard_folder_xml(name, label):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<DashboardFolder xmlns="http://soap.sforce.com/2006/04/metadata">
    <accessType>Public</accessType>
    <name>{escape(label)}</name>
    <publicFolderAccess>ReadWrite</publicFolderAccess>
</DashboardFolder>"""


def summary_report_xml(spec):
    """spec: {name, label, object, group_by, columns: [field_api_name, ...]}"""
    cols = "\n".join(
        f"""    <columns>
        <field>{c}</field>
    </columns>"""
        for c in spec.get("columns", ["NAME"])
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Report xmlns="http://soap.sforce.com/2006/04/metadata">
{cols}
    <format>Summary</format>
    <groupingsDown>
        <dateGranularity>Day</dateGranularity>
        <field>{spec["group_by"]}</field>
        <sortOrder>Asc</sortOrder>
    </groupingsDown>
    <name>{escape(spec["label"])}</name>
    <reportType>{spec["object"]}</reportType>
    <scope>organization</scope>
    <showDetails>false</showDetails>
</Report>"""


def _dashboard_component(comp):
    ctype = comp["type"]
    report = comp["report"]
    title = escape(comp["title"])
    header = escape(comp.get("header", comp["title"]))

    if ctype == "Metric":
        return f"""        <components>
            <componentType>Metric</componentType>
            <header>{header}</header>
            <metricLabel>{escape(comp.get("metric_label", "סה&quot;כ"))}</metricLabel>
            <report>{report}</report>
            <title>{title}</title>
            <useReportChart>false</useReportChart>
        </components>"""
    if ctype in ("Donut", "Pie"):
        return f"""        <components>
            <chartAxisRange>Auto</chartAxisRange>
            <componentType>{ctype}</componentType>
            <displayUnits>Auto</displayUnits>
            <drillEnabled>false</drillEnabled>
            <drillToDetailEnabled>false</drillToDetailEnabled>
            <enableHover>true</enableHover>
            <expandOtherItems>false</expandOtherItems>
            <header>{header}</header>
            <maxValuesDisplayed>10</maxValuesDisplayed>
            <report>{report}</report>
            <showPercentage>true</showPercentage>
            <showPicturesOnCharts>false</showPicturesOnCharts>
            <showTotal>true</showTotal>
            <showValues>true</showValues>
            <sortBy>RowLabelAscending</sortBy>
            <title>{title}</title>
            <useReportChart>false</useReportChart>
        </components>"""
    if ctype in ("BarGrouped", "BarStacked", "HorizontalBarGrouped"):
        return f"""        <components>
            <chartAxisRange>Auto</chartAxisRange>
            <componentType>{ctype}</componentType>
            <displayUnits>Auto</displayUnits>
            <drillEnabled>false</drillEnabled>
            <drillToDetailEnabled>false</drillToDetailEnabled>
            <enableHover>true</enableHover>
            <header>{header}</header>
            <report>{report}</report>
            <showPicturesOnCharts>false</showPicturesOnCharts>
            <sortBy>RowLabelAscending</sortBy>
            <title>{title}</title>
            <useReportChart>false</useReportChart>
        </components>"""
    raise ValueError(f"סוג component לא נתמך: {ctype}")


def dashboard_xml(spec, running_user):
    """spec: {name, label, left: [...], middle: [...], right: [...]}"""
    def section(comps):
        items = "\n".join(_dashboard_component(c) for c in comps)
        return f"""    <columnSize>Medium</columnSize>
{items}"""

    left = f"    <leftSection>\n{section(spec.get('left', []))}\n    </leftSection>"
    middle = f"    <middleSection>\n{section(spec.get('middle', []))}\n    </middleSection>"
    right = f"    <rightSection>\n{section(spec.get('right', []))}\n    </rightSection>"

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Dashboard xmlns="http://soap.sforce.com/2006/04/metadata">
    <backgroundEndColor>#F3F3F3</backgroundEndColor>
    <backgroundFadeDirection>Diagonal</backgroundFadeDirection>
    <backgroundStartColor>#FFFFFF</backgroundStartColor>
    <dashboardType>SpecifiedUser</dashboardType>
{left}
{middle}
{right}
    <runningUser>{escape(running_user)}</runningUser>
    <textColor>#000000</textColor>
    <title>{escape(spec["label"])}</title>
    <titleColor>#2B5BAE</titleColor>
    <titleSize>14</titleSize>
</Dashboard>"""


def build_folders_package(report_folders, dashboard_folders, api_version="60.0"):
    files = {}
    rf_members, df_members = [], []
    for name, label in report_folders:
        files[f"reportTypes/{name}"] = ""  # placeholder
        files[f"reports/{name}-meta.xml"] = report_folder_xml(name, label)
        rf_members.append(name)
    for name, label in dashboard_folders:
        files[f"dashboards/{name}-meta.xml"] = dashboard_folder_xml(name, label)
        df_members.append(name)

    types = {}
    if rf_members:
        types["ReportFolder"] = rf_members
    if df_members:
        types["DashboardFolder"] = df_members
    files["package.xml"] = package_xml(types, api_version)
    return files


def build_reports_dashboard_package(report_specs, dashboard_spec, running_user,
                                     report_folder, dashboard_folder,
                                     api_version="60.0"):
    files = {}
    report_members = []
    for spec in report_specs:
        member = f"{report_folder}/{spec['name']}"
        report_members.append(member)
        files[f"reports/{member}.report"] = summary_report_xml(spec)

    db_member = f"{dashboard_folder}/{dashboard_spec['name']}"
    files[f"dashboards/{db_member}.dashboard"] = dashboard_xml(dashboard_spec, running_user)

    files["package.xml"] = package_xml({
        "Report": sorted(report_members),
        "Dashboard": [db_member],
    }, api_version)
    return files
