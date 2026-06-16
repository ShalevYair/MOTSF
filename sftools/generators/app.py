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
    # הקידוד האמיתי של רכיב ה-Dashboard בעמוד בית — נלמד מ-retrieve של עמוד
    # שנשמר ידנית ב-App Builder (2026-06-11): desktopDashboards:embeddedDashboard
    # עם dashboardName = DeveloperName. הניסיונות הקודמים נכשלו:
    # wave:waveDashboard = CRM Analytics בלבד ("not a valid dashboard devName").
    return _component("desktopDashboards:embeddedDashboard", identifier, {
        "dashboardName": db["name"],
        "hideOnError": db.get("hide_on_error", "true"),
    })


DEFAULT_TEMPLATE = "home:desktopTemplate"
DEFAULT_REGIONS = ["top", "bottomLeft", "bottomRight", "sidebar"]


def home_flexipage_xml(cfg):
    """cfg: name, label, welcome_html, dashboard {name, height},
    lists [{object, filter, page_size}], sidebar_html.
    template: שם ה-template (ברירת מחדל: home:desktopTemplate).
    regions: רשימה מסודרת של שמות האזורים (ברירת מחדל: [top, bottomLeft, bottomRight, sidebar]).

    הפריסה הדיפולטיבית:
      top         — טקסט ברוכים הבאים + דשבורד (אם הוגדר)
      bottomLeft  — הרשימה הראשונה
      bottomRight — שאר הרשימות
      sidebar     — טקסט צד (מקרא)
    """
    lists = cfg.get("lists", [])
    template = cfg.get("template", DEFAULT_TEMPLATE)
    region_names = cfg.get("regions", DEFAULT_REGIONS)
    regions = []

    # top / region_names[0]
    top_name = region_names[0] if region_names else "top"
    top_items = []
    if cfg.get("welcome_html"):
        top_items.append(_component("flexipage:richText", "top_welcome",
                                    {"richTextValue": cfg["welcome_html"]}))
    if cfg.get("dashboard"):
        top_items.append(_dashboard_card(cfg["dashboard"], "top_dashboard"))
    regions.append(_region(top_name, top_items))

    # bottomLeft / region_names[1]
    if len(region_names) > 1:
        left_items = [_list_card(lst, f"left_list_{i+1}") for i, lst in enumerate(lists[:1])]
        regions.append(_region(region_names[1], left_items))

    # bottomRight / region_names[2]
    if len(region_names) > 2:
        right_items = [_list_card(lst, f"right_list_{i+1}") for i, lst in enumerate(lists[1:])]
        regions.append(_region(region_names[2], right_items))

    # sidebar / region_names[3]
    if len(region_names) > 3:
        sidebar_items = []
        if cfg.get("sidebar_html"):
            sidebar_items.append(_component("flexipage:richText", "sidebar_info",
                                            {"richTextValue": cfg["sidebar_html"]}))
        regions.append(_region(region_names[3], sidebar_items))

    regions_block = "\n".join(regions)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexiPage xmlns="http://soap.sforce.com/2006/04/metadata">
{regions_block}
    <masterLabel>{escape(cfg["label"])}</masterLabel>
    <template>
        <name>{template}</name>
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


def application_xml(app_cfg, home_flexipage_name, with_home_override=True):
    """with_home_override: כולל actionOverride על standard-home שמפנה ל-FlexiPage.
    ה-override הזה אינו עובר ב-Metadata API (מגבלה ידועה — ראו MANUAL_STEPS.md),
    ולכן עבור אפליקציה חדשה יש לפרוס בלעדיו, אחרת ה-deploy מתגלגל אחורה
    והאפליקציה כלל לא נוצרת. שיוך עמוד הבית נעשה ידנית ב-Lightning App Builder."""
    tabs = "\n".join(f"    <tabs>{t}</tabs>" for t in app_cfg["tabs"])
    override = f"""    <actionOverrides>
        <actionName>View</actionName>
        <content>{home_flexipage_name}</content>
        <formFactor>Large</formFactor>
        <pageOrSobjectType>standard-home</pageOrSobjectType>
        <type>Flexipage</type>
    </actionOverrides>
""" if with_home_override else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomApplication xmlns="http://soap.sforce.com/2006/04/metadata">
{override}    <formFactors>Large</formFactors>
    <label>{escape(app_cfg["label"])}</label>
    <navType>Standard</navType>
{tabs}
    <uiType>Lightning</uiType>
</CustomApplication>"""


def list_view_xml(filter_name, label, columns, filters=None, boolean_filter=None):
    """filters: [[field, operation, value], ...] — operation כמו equals/notEqual.
    שמות שדות מותאמים — bare (StatusCd__c), כמו ב-columns. סדר תגיות: אלפביתי."""
    cols = "\n".join(f"        <columns>{c}</columns>" for c in columns)
    bf = (f"\n        <booleanFilter>{escape(boolean_filter)}</booleanFilter>"
          if boolean_filter else "")
    filters_block = ""
    if filters:
        filters_block = "\n" + "\n".join(
            f"""        <filters>
            <field>{field}</field>
            <operation>{op}</operation>
            <value>{escape(str(value))}</value>
        </filters>"""
            for field, op, value in filters)
    return f"""    <listViews>
        <fullName>{filter_name}</fullName>{bf}
{cols}
        <filterScope>Everything</filterScope>{filters_block}
        <label>{escape(label)}</label>
    </listViews>"""


def _collect_list_views(cfg):
    """כל תצוגות הרשימה של הפרויקט: גם מ-flexipage.lists (עם columns) וגם
    מהמפתח העצמאי list_views (תצוגות מסוננות שלא מוצגות בעמוד הבית)."""
    specs = []
    for lst in cfg["flexipage"].get("lists", []):
        if lst.get("columns"):
            specs.append({"object": lst["object"], "name": lst.get("filter", "All"),
                          "label": lst.get("filter_label", "הכל"),
                          "columns": lst["columns"], "filters": lst.get("filters"),
                          "boolean_filter": lst.get("boolean_filter")})
    for lv in cfg.get("list_views", []):
        specs.append({"object": lv["object"], "name": lv["name"], "label": lv["label"],
                      "columns": lv["columns"], "filters": lv.get("filters"),
                      "boolean_filter": lv.get("boolean_filter")})
    return specs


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

    # קיבוץ לפי אובייקט — קובץ .object אחד עם כל התצוגות שלו (אחרת תצוגה
    # שנייה על אותו אובייקט דורסת את הראשונה)
    by_object = {}
    for spec in _collect_list_views(cfg):
        by_object.setdefault(spec["object"], []).append(spec)
    lv_members = []
    for obj, specs in by_object.items():
        blocks = []
        for s in specs:
            lv_members.append(f"{obj}.{s['name']}")
            blocks.append(list_view_xml(s["name"], s["label"], s["columns"],
                                        s.get("filters"), s.get("boolean_filter")))
        blocks_xml = "\n".join(blocks)
        files[f"objects/{obj}.object"] = f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">
{blocks_xml}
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
    lv = [f"{s['object']}.{s['name']}" for s in _collect_list_views(cfg)]
    if lv:
        infra_types["ListView"] = lv
    infra_files["package.xml"] = package_xml(infra_types, api_version)

    # האפליקציה נפרסת בלי ה-actionOverride על דף הבית — ה-override אינו עובר
    # ב-API (מגבלה ידועה), ועבור אפליקציה חדשה הכשלתו תגלגל אחורה את כל ה-deploy
    # והאפליקציה כלל לא תיווצר. שיוך עמוד הבית = צעד ידני (MANUAL_STEPS.md).
    app_files = {
        "package.xml": package_xml({"CustomApplication": [app_name]}, api_version),
        app_path: application_xml(cfg["app"], cfg["flexipage"]["name"],
                                  with_home_override=False),
    }
    return infra_files, app_files
