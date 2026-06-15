"""בדיקות ל-utilities של הלקוח (offline, בלי org)."""

from sftools.client import soql_quote


def test_soql_quote_escapes_single_quote():
    assert soql_quote("O'Brien") == "O\\'Brien"


def test_soql_quote_escapes_backslash_before_quote():
    # backslash מוכפל קודם, אחרת ה-escape של הגרש היה נשבר
    assert soql_quote("a\\b") == "a\\\\b"


def test_soql_quote_plain_value_unchanged():
    assert soql_quote("בקשה 002") == "בקשה 002"


def test_soql_quote_coerces_non_str():
    assert soql_quote(42) == "42"
