"""
sftools.client — לקוח מאוחד ל-REST API, Tooling API ו-Composite.
"""

import time
from urllib.parse import quote

import requests

API_VERSION = "60.0"

# retry על שגיאות *חולפות* בלבד (5xx זמני / timeout / נפילת חיבור). 4xx
# מוחזר מיד — שגיאת לקוח לא נפתרת בניסיון חוזר. backoff מעריכי: 0.5, 1, 2 ש'.
MAX_RETRIES = 3
BACKOFF_BASE = 0.5
TRANSIENT_STATUS = frozenset({500, 502, 503, 504})


def soql_quote(value):
    """בורח מערך לפני שיבוצו בין גרשיים בודדים ב-SOQL: `WHERE Name = '{...}'`.
    SOQL מחייב escape ל-backslash ואז לגרש בודד. בלי זה ערך עם `'` שובר את
    השאילתה (ובמקרה הגרוע — הזרקת SOQL)."""
    return str(value).replace("\\", "\\\\").replace("'", "\\'")


class SfClient:
    def __init__(self, instance_url, access_token, api_version=API_VERSION):
        self.instance_url = instance_url
        self.access_token = access_token
        self.api_version = api_version
        self.api = f"{instance_url}/services/data/v{api_version}"
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

    # --------------------------------------------------------------- transport

    def _request(self, method, url, **kwargs):
        """עטיפת `requests` עם retry על שגיאות חולפות בלבד. מנסה עד
        MAX_RETRIES פעמים; חוזר רק על 5xx זמני / Timeout / ConnectionError,
        לא על 4xx (שלא ייפתרו בניסיון חוזר). מחזיר את ה-Response — הקורא
        אחראי ל-raise_for_status / בדיקת status_code כמו קודם."""
        for attempt in range(MAX_RETRIES):
            last = attempt == MAX_RETRIES - 1
            try:
                r = requests.request(method, url, **kwargs)
            except (requests.Timeout, requests.ConnectionError):
                if last:
                    raise
            else:
                if r.status_code not in TRANSIENT_STATUS or last:
                    return r
            time.sleep(BACKOFF_BASE * (2 ** attempt))

    # ------------------------------------------------------------------ REST

    def soql(self, query):
        r = self._request("GET", f"{self.api}/query?q={quote(query)}",
                          headers=self.headers, timeout=30)
        r.raise_for_status()
        return r.json().get("records", [])

    def describe(self, sobject):
        """describe של REST — מציג רק שדות שיש עליהם FLS למשתמש הנוכחי!"""
        r = self._request("GET", f"{self.api}/sobjects/{sobject}/describe",
                          headers=self.headers, timeout=30)
        if r.status_code != 200:
            return None
        return r.json()

    def insert(self, sobject, body):
        return self._request("POST", f"{self.api}/sobjects/{sobject}",
                             headers=self.headers, json=body, timeout=30)

    def composite_insert(self, records):
        """הכנסה בצבירים של עד 200. מחזיר (created_count, [(record, error)])."""
        created, failed = 0, []
        for i in range(0, len(records), 200):
            chunk = records[i:i + 200]
            r = self._request("POST", f"{self.api}/composite/sobjects", headers=self.headers,
                              json={"allOrNone": False, "records": chunk}, timeout=60)
            results = r.json() if r.status_code == 200 else None
            if not isinstance(results, list):
                failed.extend((rec, str(results or r.text[:300])) for rec in chunk)
                continue
            for rec, res in zip(chunk, results, strict=False):
                if res.get("success"):
                    created += 1
                else:
                    errs = "; ".join(e.get("message", "") for e in res.get("errors", []))
                    failed.append((rec, errs))
        return created, failed

    def analytics_report_types(self):
        """רשימת ה-report types הזמינים (Analytics REST).
        מחזיר set של שמות type (למשל CustomEntity$Request__c), או None בכשל."""
        r = self._request("GET", f"{self.api}/analytics/reportTypes",
                          headers=self.headers, timeout=30)
        if r.status_code != 200:
            return None
        types = set()
        try:
            for category in r.json():
                for rt in category.get("reportTypes", []):
                    if rt.get("type"):
                        types.add(rt["type"])
        except (ValueError, AttributeError, TypeError):
            return None
        return types

    # --------------------------------------------------------------- Tooling

    def tooling_query(self, query):
        """שאילתת Tooling — מציגה מטאדאטה בלי תלות ב-FLS."""
        url = f"{self.api}/tooling/query"
        r = self._request("GET", url, headers=self.headers, params={"q": query}, timeout=30)
        r.raise_for_status()
        return r.json().get("records", [])
