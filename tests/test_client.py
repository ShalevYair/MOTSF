"""בדיקות ל-utilities ולשכבת ה-transport של הלקוח (offline, בלי org)."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from sftools.client import SfClient, soql_quote


def test_soql_quote_escapes_single_quote():
    assert soql_quote("O'Brien") == "O\\'Brien"


def test_soql_quote_escapes_backslash_before_quote():
    # backslash מוכפל קודם, אחרת ה-escape של הגרש היה נשבר
    assert soql_quote("a\\b") == "a\\\\b"


def test_soql_quote_plain_value_unchanged():
    assert soql_quote("בקשה 002") == "בקשה 002"


def test_soql_quote_coerces_non_str():
    assert soql_quote(42) == "42"


# --------------------------------------------------------------- retry/backoff

def _resp(status, payload=None):
    r = MagicMock(status_code=status)
    r.json.return_value = payload or {}
    return r


def _client():
    return SfClient("https://example.my.salesforce.com", "tok")


def test_request_retries_on_500_then_succeeds():
    # 500 חולף ואז 200 — soql מחזיר את הרשומות, requests נקרא פעמיים
    ok = _resp(200, {"records": [{"Id": "001"}]})
    with patch("sftools.client.requests.request",
               side_effect=[_resp(500), ok]) as m, \
         patch("sftools.client.time.sleep") as sleep:
        rows = _client().soql("SELECT Id FROM Account")
    assert rows == [{"Id": "001"}]
    assert m.call_count == 2
    assert sleep.call_count == 1


def test_request_does_not_retry_on_400():
    # 4xx — שגיאת לקוח, אין retry; raise_for_status מציף את ה-HTTPError
    bad = _resp(400)
    bad.raise_for_status.side_effect = requests.HTTPError("400")
    with patch("sftools.client.requests.request", return_value=bad) as m, \
         patch("sftools.client.time.sleep"):
        with pytest.raises(requests.HTTPError):
            _client().soql("SELECT Id FROM Account")
    assert m.call_count == 1


def test_request_retries_on_timeout_then_succeeds():
    # Timeout חולף ואז הצלחה
    ok = _resp(200, {"records": []})
    with patch("sftools.client.requests.request",
               side_effect=[requests.Timeout(), ok]) as m, \
         patch("sftools.client.time.sleep"):
        rows = _client().soql("SELECT Id FROM Account")
    assert rows == []
    assert m.call_count == 2


def test_request_gives_up_after_max_retries():
    # 500 קבוע — אחרי MAX_RETRIES הניסיון האחרון מוחזר; raise_for_status מציף
    persistent = _resp(503)
    persistent.raise_for_status.side_effect = requests.HTTPError("503")
    with patch("sftools.client.requests.request", return_value=persistent) as m, \
         patch("sftools.client.time.sleep"):
        with pytest.raises(requests.HTTPError):
            _client().soql("SELECT Id FROM Account")
    assert m.call_count == 3
