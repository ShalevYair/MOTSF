"""
sftools.seed — יצירת רשומות דמו דרך REST.

קלט: רשימת רשומות עם מפתחות מיוחדים:
  _object — שם ה-API של הישות
  _alias  — שם פנימי שרשומות מאוחרות יכולות להפנות אליו: "@alias" בשדה Lookup

אידמפוטנטי: רשומה עם Name שכבר קיים באותה ישות מדולגת (וה-alias שלה
מקבל את ה-Id הקיים).
"""


def run_seed(client, records, verbose=True):
    aliases = {}
    created = skipped = 0
    failures = []

    for rec in records:
        obj = rec["_object"]
        alias = rec.get("_alias")
        name = rec.get("Name")

        if name:
            safe_name = name.replace("\\", "\\\\").replace("'", "\\'")
            existing = client.soql(f"SELECT Id FROM {obj} WHERE Name = '{safe_name}'")
            if existing:
                if alias:
                    aliases[alias] = existing[0]["Id"]
                skipped += 1
                if verbose:
                    print(f"  ⏭️  {obj}: '{name}' כבר קיים")
                continue

        body = {}
        for k, v in rec.items():
            if k.startswith("_"):
                continue
            if isinstance(v, str) and v.startswith("@"):
                ref = v[1:]
                if ref not in aliases:
                    failures.append((rec, f"alias לא ידוע: {v}"))
                    body = None
                    break
                v = aliases[ref]
            body[k] = v
        if body is None:
            continue

        r = client.insert(obj, body)
        if r.status_code in (200, 201):
            rid = r.json()["id"]
            if alias:
                aliases[alias] = rid
            created += 1
            if verbose:
                print(f"  ✅ {obj}: '{name or rid}'")
        else:
            failures.append((rec, r.text[:300]))
            if verbose:
                print(f"  ❌ {obj}: '{name}' — {r.text[:200]}")

    if verbose:
        print(f"\n  📊 סיכום: ✅ {created} נוצרו | ⏭️ {skipped} קיימים | ❌ {len(failures)} נכשלו")
    return created, skipped, failures
