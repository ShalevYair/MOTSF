"""
sftools.generators.app — עמוד בית מותאם (FlexiPage), טאבים, ושיוך לאפליקציה.

מחליף את עמוד ה-Home הדיפולטיבי של Salesforce (ווידג'טים של CRM מכירות)
בעמוד עם תוכן רלוונטי: ברוכים הבאים + רשימות רשומות (List Views).

לקחים:
- תבנית עמוד הבית: home:desktopTemplate עם אזורים top/bottomLeft/bottomRight/sidebar
  (flexipage:homeTemplateDesktop לא קיים — אומת בהרצה)
- השיוך נעשה דרך actionOverride על standard-home ב-CustomApplication.
  deploy של אפליקציה מחליף (לא ממזג) — חובה לכלול את כל הטאבים!
- טאב חדש: customObject=true + label + motif (התווית באפליקציה מגיעה מהטאב)
"""

from xml.sax.saxutils import escape

from ..deploy import package_xml


def _component(component_name, identifier, properties):
    props = "\n".join(
        f"""            <componentInstanceProperties>
                <name>{name}</name>
                <value>{escape(str(value))}</value>
            </componentInstanceProperties>"""
        for name, value in sorted(properties.items())
    )
    return f"""        <itemInstances>
            <componentInstance>
{props}
                <componentName>{component_name}</componentName>
                <identifier>{identifier}</identifier>
            </componentInstance>
        </itemInstances>"""


def _region(name, items):
    items_block = "\n".join(items)
    return f"""    <flexiPageRegions>
{items_block}
        <name>{name}</name>
        <type>Region</type>
    </flexiPageRegions>"""


def _list_card(lst, identifier):
    # המאפיינים המוכחים: entityName + filterName (objectApiName/pageSize לא חוקיים)
    return _component("flexipage:filterListCard", identifier, {
        "entityName": lst["object"],
        "filterName": lst.get("filter", "All"),
    })


def _dashboard_card(db, identifier):
    # ⚠️ wave:waveDashboard מקבל רק דשבורד CRM Analytics — דשבורד Lightning
    # רגיל נדחה ("not a valid dashboard devName", אומת 2026-06-11).
    # שיבוץ דשבורד רגיל בעמוד הבית — רק ידנית ב-App Builder (MANUAL_STEPS.md);
    # ה-cfg "dashboard" ב-app_home.json הוסר עד שתימצא דרך API.
    return _component("wave:waveDashboard", identifier, {
        "dashboardId": db["name"],
        "height": db.get("height", 500),
        "hideOnError": "false",
        "openLinksInNewWindow": "true",
        "showHeader": "true",
        "showSharing": "false",
        "showTitle": "true",
    })


def home_flexipage_xml(cfg):
    """cfg: name, label, welcome_html, dashboard {name, height},
    lists [{object, filter, page_size}], sidebar_html.

    פריסה על home:desktopTemplate:
      top         — טקסט ברוכים הבאים + דשבורד (אם הוגדר)
      bottomLeft  — הרשימה הראשונה
      bottomRight — שאר הרשימות
      sidebar     — טקסט צד (מקרא)
    """
    lists = cfg.get("lists", [])
    regions = []

    top_items = []
    if cfg.get("welcome_html"):
        top_items.append(_component("flexipage:richText", "top_welcome",
                                    {"richTextValue": cfg["welcome_html"]}))
    if cfg.get("dashboard"):
        top_items.append(_dashboard_card(cfg["dashboard"], "top_dashboard"))
    regions.append(_region("top", top_items))

    left_items = [_list_card(lst, f"left_list_{i+1}") for i, lst in enumerate(lists[:1])]
    regions.append(_region("bottomLeft", left_items))

    right_items = [_list_card(lst, f"right_list_{i+1}") for i, lst in enumerate(lists[1:])]
    regions.append(_region("bottomRight", right_items))

    sidebar_items = []
    if cfg.get("sidebar_html"):
        sidebar_items.append(_component("flexipage:richText", "sidebar_info",
                                        {"richTextValue": cfg["sidebar_html"]}))
    regions.append(_region("sidebar", sidebar_items))

    regions_block = "\n".join(regions)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexiPage xmlns="http://soap.sforce.com/2006/04/metadata">
{regions_block}
    <masterLabel>{escape(cfg["label"])}</masterLabel>
    <template>
        <name>home:desktopTemplate</name>
    </template>
    <type>HomePage</type>
</FlexiPage>"""


def custom_tab_xml(label, motif="Custom53"):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomTab xmlns="http://soap.sforce.com/2006/04/metadata">
    <customObject>true</customObject>
    <label>{escape(label)}</label>
    <motif>{motif}: {motif}</motif>
</CustomTab>"""


def application_xml(app_cfg, home_flexipage_name):
    tabs = "\n".join(f"    <tabs>{t}</tabs>" for t in app_cfg["tabs"])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomApplication xmlns="http://soap.sforce.com/2006/04/metadata">
    <actionOverrides>
        <actionName>View</actionName>
        <content>{home_flexipage_name}</content>
        <formFactor>Large</formFactor>
        <pageOrSobjectType>standard-home</pageOrSobjectType>
        <type>Flexipage</type>
    </actionOverrides>
    <formFactors>Large</formFactors>
    <label>{escape(app_cfg["label"])}</label>
    <navType>Standard</navType>
{tabs}
    <uiType>Lightning</uiType>
</CustomApplication>"""


def list_view_xml(filter_name, label, columns):
    cols = "\n".join(f"        <columns>{c}</columns>" for c in columns)
    return f"""    <listViews>
        <fullName>{filter_name}</fullName>
{cols}
        <filterScope>Everything</filterScope>
        <label>{escape(label)}</label>
    </listViews>"""


def build_home_package(cfg, api_version="60.0"):
    """cfg: {"app": {...}, "flexipage": {...}} — מחזיר קבצים ל-deploy_and_wait.

    app יכול לכלול create_tabs: [{"name": "License__c", "label": "רישיונות",
    "motif": "Custom53"}] — טאבים שייווצרו לפני שהאפליקציה מפנה אליהם.

    כל ערך ב-flexipage.lists שכולל "columns" מקבל גם ListView בשם filter —
    ישויות שנוצרו דרך ה-API לא מקבלות תצוגת 'All' אוטומטית (אומת בהרצה)."""
    fp = cfg["flexipage"]
    app = cfg["app"]
    create_tabs = app.get("create_tabs", [])

    types = {
        "FlexiPage": [fp["name"]],
        "CustomApplication": [app["name"]],
    }
    if create_tabs:
        types["CustomTab"] = [t["name"] for t in create_tabs]

    files = {
        f"flexipages/{fp['name']}.flexipage": home_flexipage_xml(fp),
        f"applications/{app['name']}.app": application_xml(app, fp["name"]),
    }
    for t in create_tabs:
        files[f"tabs/{t['name']}.tab"] = custom_tab_xml(t["label"], t.get("motif", "Custom53"))

    lv_members = []
    for lst in fp.get("lists", []):
        if not lst.get("columns"):
            continue
        obj = lst["object"]
        filter_name = lst.get("filter", "All")
        lv_members.append(f"{obj}.{filter_name}")
        lv_block = list_view_xml(filter_name, lst.get("filter_label", "הכל"), lst["columns"])
        files[f"objects/{obj}.object"] = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">
{lv_block}
</CustomObject>"""
    if lv_members:
        types["ListView"] = lv_members

    files["package.xml"] = package_xml(types, api_version)
    return files


def build_home_packages_split(cfg, api_version="60.0"):
    """כמו build_home_package, אבל בשתי חבילות נפרדות:
    (1) תשתית — טאבים, List Views, FlexiPage; (2) האפליקציה עם ה-actionOverride.
    ה-override על standard-home מאומת מול FlexiPage קיים — באותה חבילה
    האימות נכשל (אומת בהרצה), לכן האפליקציה חייבת deploy שני."""
    all_files = build_home_package(cfg, api_version)
    app_name = cfg["app"]["name"]
    app_path = f"applications/{app_name}.app"

    infra_files = {p: c for p, c in all_files.items()
                   if p not in ("package.xml", app_path)}
    infra_types = {}
    fp = cfg["flexipage"]
    infra_types["FlexiPage"] = [fp["name"]]
    tabs = [t["name"] for t in cfg["app"].get("create_tabs", [])]
    if tabs:
        infra_types["CustomTab"] = tabs
    lv = [f"{l['object']}.{l.get('filter', 'All')}" for l in fp.get("lists", []) if l.get("columns")]
    if lv:
        infra_types["ListView"] = lv
    infra_files["package.xml"] = package_xml(infra_types, api_version)

    app_files = {
        "package.xml": package_xml({"CustomApplication": [app_name]}, api_version),
        app_path: all_files[app_path],
    }
    return infra_files, app_files
