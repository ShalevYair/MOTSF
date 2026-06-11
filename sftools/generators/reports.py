"""
sftools.generators.reports — מחולל Reports ו-Dashboards.

סוגים:
- Summary Report: ספירת רשומות מקובצות לפי שדה (לגרפים)
- Tabular Report: טבלה פשוטה
- Dashboard: עד 3 עמודות, כל component מפנה לדוח

פרטים טכניים:
- reportType של custom object: CustomEntity$Request__c (לא Request__c!) —
  "invalid report type" אומת בהרצה 2026-06-11
- עמודות: שדות סטנדרטיים בפורמט CUST_* (CUST_NAME, CUST_CREATED_DATE),
  שדות מותאמים בפורמט Obj__c.Field__c (נקודה; ה-$ שייך רק ל-reportType)
- showPicturesOnCharts מותר רק ברכיבי bar אופקיים — לא לכלול בכלל
- תיקיות: ReportFolder + DashboardFolder בפריסה נפרדת (נדרשות לפני הדוחות)
- dashboardType=SpecifiedUser דורש runningUser (username מה-config)
- summary report עם groupingsDown + showDetails=false = ספירה לפי קבוצה
- componentType חוקיים בלבד (HorizontalBarGrouped לא קיים — Bar הוא האופקי)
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


# שדות סטנדרטיים ב-report type של custom object מקבלים קידומת CUST_
STD_REPORT_COLUMNS = {
    "ID": "CUST_ID",
    "NAME": "CUST_NAME",
    "OWNER": "CUST_OWNER",
    "CREATED_DATE": "CUST_CREATED_DATE",
    "CREATEDBY_USER": "CUST_CREATEDBY_USER",
    "LAST_UPDATE": "CUST_LAST_UPDATE",
    "LAST_ACTIVITY": "CUST_LAST_ACTIVITY",
}


def report_type_name(obj):
    """שם ה-report type הסטנדרטי של custom object: CustomEntity$Obj__c."""
    return f"CustomEntity${obj}"


def _report_column(obj, field):
    """תרגום שם שדה לשם עמודה בדוח על custom object.
    שדה מותאם: Obj__c.Field__c (נקודה! ה-$ שייך רק ל-reportType) —
    אומת מול קובץ דוח אמיתי; $ נותן 'no CustomField named X found'."""
    if field in STD_REPORT_COLUMNS:
        return STD_REPORT_COLUMNS[field]
    if "." in field or field.startswith("CUST_"):
        return field  # כבר בפורמט הסופי
    return f"{obj}.{field}"


def summary_report_xml(spec):
    """spec: {name, label, object, group_by, columns: [field_api_name, ...]}"""
    obj = spec["object"]
    group_col = _report_column(obj, spec["group_by"])
    # שדה הקיבוץ אסור שיופיע גם כעמודה — "You can't include groupings
    # in the selected columns list" (אומת בהרצה 2026-06-11)
    col_names = [_report_column(obj, c) for c in spec.get("columns", ["NAME"])]
    cols = "\n".join(
        f"""    <columns>
        <field>{c}</field>
    </columns>"""
        for c in col_names if c != group_col
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Report xmlns="http://soap.sforce.com/2006/04/metadata">
{cols}
    <format>Summary</format>
    <groupingsDown>
        <dateGranularity>Day</dateGranularity>
        <field>{_report_column(obj, spec["group_by"])}</field>
        <sortOrder>Asc</sortOrder>
    </groupingsDown>
    <name>{escape(spec["label"])}</name>
    <reportType>{report_type_name(obj)}</reportType>
    <scope>organization</scope>
    <showDetails>false</showDetails>
</Report>"""


def _dashboard_component(comp):
    ctype = comp["type"]
    report = comp["report"]
    title = escape(comp["title"])
    header = escape(comp.get("header", comp["title"]))

    if ctype == "Metric":
        # רכיב Metric חייב את שלושת צבעי האינדיקטור — אחרת
        # "missing indicatorLowColor attribute" (אומת בהרצה 2026-06-11)
        return f"""        <components>
            <componentType>Metric</componentType>
            <header>{header}</header>
            <indicatorHighColor>#54C254</indicatorHighColor>
            <indicatorLowColor>#C25454</indicatorLowColor>
            <indicatorMiddleColor>#C2C254</indicatorMiddleColor>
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
            <header>{header}</header>
            <maxValuesDisplayed>10</maxValuesDisplayed>
            <report>{report}</report>
            <showPercentage>true</showPercentage>
            <showTotal>true</showTotal>
            <showValues>true</showValues>
            <sortBy>RowLabelAscending</sortBy>
            <title>{title}</title>
            <useReportChart>false</useReportChart>
        </components>"""
    # ערכי enum חוקיים בלבד (DashboardComponentType) — Bar הוא הגרף האופקי;
    # 'HorizontalBarGrouped' לא קיים (אומת בהרצה 2026-06-11)
    if ctype in ("Bar", "BarGrouped", "BarStacked", "BarStacked100",
                 "Column", "ColumnGrouped", "ColumnStacked", "ColumnStacked100",
                 "Line", "LineGrouped", "Funnel"):
        return f"""        <components>
            <chartAxisRange>Auto</chartAxisRange>
            <componentType>{ctype}</componentType>
            <displayUnits>Auto</displayUnits>
            <drillEnabled>false</drillEnabled>
            <drillToDetailEnabled>false</drillToDetailEnabled>
            <enableHover>true</enableHover>
            <header>{header}</header>
            <report>{report}</report>
            <sortBy>RowLabelAscending</sortBy>
            <title>{title}</title>
            <useReportChart>false</useReportChart>
        </components>"""
    raise ValueError(
        f"סוג component לא נתמך: {ctype} — "
        "חוקיים: Metric, Donut, Pie, Bar, BarGrouped, BarStacked, Column, "
        "ColumnGrouped, ColumnStacked, Line, LineGrouped, Funnel")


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
