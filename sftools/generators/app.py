"""
sftools.generators.app — עמוד בית מותאם (FlexiPage) ושיוכו לאפליקציה.

מחליף את עמוד ה-Home הדיפולטיבי של Salesforce (ווידג'טים של CRM מכירות)
בעמוד עם תוכן רלוונטי: ברוכים הבאים + רשימות רשומות (List Views).

השיוך נעשה דרך actionOverride על standard-home ב-CustomApplication —
לכן ה-deploy כולל גם את הגדרת האפליקציה המלאה (deploy של אפליקציה מחליף,
לא ממזג — חובה לכלול את כל הטאבים!).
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


def home_flexipage_xml(cfg):
    """cfg: name, label, welcome_html, lists [{object, filter, page_size}], sidebar_html"""
    main_items = []
    if cfg.get("welcome_html"):
        main_items.append(_component("flexipage:richText", "main_welcome",
                                     {"richTextValue": cfg["welcome_html"]}))
    for i, lst in enumerate(cfg.get("lists", []), start=1):
        main_items.append(_component("flexipage:filterListCard", f"main_list_{i}", {
            "enableInlineEdit": "false",
            "filterName": lst.get("filter", "All"),
            "hideActionBar": "false",
            "objectApiName": lst["object"],
            "pageSize": lst.get("page_size", 10),
        }))

    regions = [_region("main", main_items)]
    if cfg.get("sidebar_html"):
        regions.append(_region("sidebar", [
            _component("flexipage:richText", "sidebar_info",
                       {"richTextValue": cfg["sidebar_html"]})]))
    regions_block = "\n".join(regions)

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexiPage xmlns="http://soap.sforce.com/2006/04/metadata">
{regions_block}
    <masterLabel>{escape(cfg["label"])}</masterLabel>
    <template>
        <name>flexipage:homeTemplateDesktop</name>
    </template>
    <type>HomePage</type>
</FlexiPage>"""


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


def build_home_package(cfg, api_version="60.0"):
    """cfg: {"app": {...}, "flexipage": {...}} — מחזיר קבצים ל-deploy_and_wait."""
    fp = cfg["flexipage"]
    app = cfg["app"]
    files = {
        "package.xml": package_xml({
            "FlexiPage": [fp["name"]],
            "CustomApplication": [app["name"]],
        }, api_version),
        f"flexipages/{fp['name']}.flexipage": home_flexipage_xml(fp),
        f"applications/{app['name']}.app": application_xml(app, fp["name"]),
    }
    return files
