"""
sftools.fls — הרשאות אובייקט ושדה (ObjectPermissions / FieldPermissions).

הלקח המרכזי: שדה שנוצר דרך API נוצר ללא FLS לאף פרופיל — גם לא לאדמין.
חובה להעניק FieldPermissions אחרי כל יצירת שדות, אחרת הם בלתי-נראים.
"""

from .client import soql_quote


def ensure_permission_set(client, name, label, objects=None, assign_to_username=None,
                          verbose=True):
    """יוצר/מאתר Permission Set, מוסיף ObjectPermissions ומשייך למשתמש.
    מחזיר את ה-Id או None."""
    ps = client.soql(f"SELECT Id FROM PermissionSet WHERE Name = '{soql_quote(name)}'")
    if ps:
        ps_id = ps[0]["Id"]
        if verbose:
            print(f"  ℹ️  Permission Set '{name}' קיים ({ps_id})")
    else:
        r = client.insert("PermissionSet", {"Name": name, "Label": label})
        if r.status_code not in (200, 201):
            print(f"  ❌ יצירת PermissionSet נכשלה: {r.text[:300]}")
            return None
        ps_id = r.json()["id"]
        if verbose:
            print(f"  ✅ Permission Set '{name}' נוצר ({ps_id})")

    if objects:
        existing = {rec["SobjectType"] for rec in client.soql(
            f"SELECT SobjectType FROM ObjectPermissions WHERE ParentId = '{ps_id}'")}
        to_add = [{
            "attributes": {"type": "ObjectPermissions"},
            "ParentId": ps_id, "SobjectType": obj,
            "PermissionsRead": True, "PermissionsCreate": True,
            "PermissionsEdit": True, "PermissionsDelete": True,
            "PermissionsViewAllRecords": True, "PermissionsModifyAllRecords": True,
        } for obj in objects if obj not in existing]
        if to_add:
            created, failed = client.composite_insert(to_add)
            if verbose:
                print(f"  🛡️  ObjectPermissions: ✅ {created} נוספו, ❌ {len(failed)} נכשלו")
                for rec, err in failed:
                    print(f"     ❌ {rec['SobjectType']}: {err}")
        elif verbose:
            print("  🛡️  ObjectPermissions: הכל קיים")

    if assign_to_username:
        users = client.soql(
            f"SELECT Id FROM User WHERE Username = '{soql_quote(assign_to_username)}'")
        if users:
            user_id = users[0]["Id"]
            assigned = client.soql(
                f"SELECT Id FROM PermissionSetAssignment "
                f"WHERE PermissionSetId = '{ps_id}' AND AssigneeId = '{user_id}'")
            if not assigned:
                r = client.insert("PermissionSetAssignment",
                                  {"PermissionSetId": ps_id, "AssigneeId": user_id})
                if verbose:
                    ok = r.status_code in (200, 201)
                    print(f"  👤 שיוך למשתמש: {'✅' if ok else '❌ ' + r.text[:200]}")
            elif verbose:
                print("  👤 שיוך למשתמש: כבר קיים")
    return ps_id


def profile_permission_set_id(client, profile_name):
    """ה-Permission Set הפנימי של פרופיל — דרכו מעניקים FLS לפרופיל."""
    recs = client.soql(
        f"SELECT Id FROM PermissionSet "
        f"WHERE IsOwnedByProfile = true AND Profile.Name = '{soql_quote(profile_name)}'")
    return recs[0]["Id"] if recs else None


def grant_fls(client, parent_id, parent_label, inventory, verbose=True):
    """מעניק Read+Edit על כל השדות שב-inventory ({Object__c: set(Field__c)}).
    שדות חובה / Master-Detail ייכשלו — צפוי ולא מזיק."""
    existing = {rec["Field"] for rec in client.soql(
        f"SELECT Field FROM FieldPermissions WHERE ParentId = '{parent_id}'")}

    records = []
    for obj, fields in inventory.items():
        if not fields:
            continue
        for fld in sorted(fields):
            full = f"{obj}.{fld}"
            if full in existing:
                continue
            records.append({
                "attributes": {"type": "FieldPermissions"},
                "ParentId": parent_id, "SobjectType": obj, "Field": full,
                "PermissionsRead": True, "PermissionsEdit": True,
            })

    if not records:
        if verbose:
            print(f"  ✅ {parent_label}: כל הרשאות השדה כבר קיימות")
        return 0, []

    created, failed = client.composite_insert(records)
    # "bad value for restricted picklist field" על FieldPermissions.Field =
    # השדה אינו ניתן ל-FLS (שדה חובה / Master-Detail) — תמיד גלוי, צפוי ולא מזיק
    expected = [(rec, err) for rec, err in failed if "restricted picklist" in err]
    real = [(rec, err) for rec, err in failed if "restricted picklist" not in err]
    if verbose:
        print(f"  📝 {parent_label}: ✅ {created} הרשאות שדה נוספו"
              + (f", ⏭️ {len(expected)} שדות חובה (תמיד גלויים — צפוי)" if expected else "")
              + (f", ❌ {len(real)} נכשלו" if real else ""))
        for rec, err in real:
            print(f"     ❌ {rec['Field']}: {err}")
    return created, real
