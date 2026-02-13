"""Tests for MisNomer semantic mismatch detector."""
from misnomer import extract_functions, compute_score, scan, to_sarif, tokenize_name


def test_extract_functions_basic():
    source = 'def validate_email(email):\n    """Validate email."""\n    return email.strip()\n\ndef add(a, b):\n    return a + b\n'
    funcs = extract_functions(source)
    assert len(funcs) == 2
    assert funcs[0].name == "validate_email"
    assert funcs[0].docstring == "Validate email."
    assert funcs[1].name == "add"
    assert funcs[1].lineno == 5


def test_tokenize_name_snake_case():
    assert tokenize_name("validate_email") == ["validate", "email"]
    assert tokenize_name("get_user_by_id") == ["get", "user", "by", "id"]
    assert tokenize_name("x") == []


def test_tokenize_name_camel_case():
    tokens = tokenize_name("validateEmail")
    assert "validate" in tokens
    assert "email" in tokens


def test_misleading_validate():
    source = "def validate_email(email):\n    return email.strip()\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1
    assert findings[0].name == "validate_email"
    assert findings[0].score < 0.5
    assert "validate" in findings[0].reason.lower()


def test_honest_validate():
    source = (
        "def validate_input(data):\n"
        "    if not data:\n"
        "        raise ValueError('Empty')\n"
        "    if len(data) > 100:\n"
        "        raise ValueError('Too long')\n"
        "    return True\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) == 0


def test_sort_docstring_contradiction():
    source = (
        "def sort_prices(prices):\n"
        '    """Sort prices in ascending order."""\n'
        "    return sorted(prices, reverse=True)\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1
    matched = [f for f in findings if "ascending" in f.reason.lower() or "descending" in f.reason.lower()]
    assert len(matched) >= 1


def test_misleading_delete():
    source = "def delete_user(user_id):\n    print('hello')\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1
    assert findings[0].name == "delete_user"
    assert "delete" in findings[0].reason.lower()


def test_sarif_structure():
    source = "def delete_user(uid):\n    print('noop')\n"
    findings = scan(source, "app.py", threshold=0.5)
    sarif = to_sarif(findings)
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["tool"]["driver"]["name"] == "MisNomer"
    assert len(sarif["runs"][0]["results"]) == len(findings)
    if findings:
        loc = sarif["runs"][0]["results"][0]["locations"][0]
        assert loc["physicalLocation"]["artifactLocation"]["uri"] == "app.py"


def test_no_false_positive_simple():
    source = "def greet(name):\n    return f'Hello, {name}!'\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) == 0


def test_no_false_positive_unknown_verb():
    source = "def frobnicate(data):\n    return data[::-1]\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) == 0


def test_empty_function_body():
    source = "def validate_token(tok):\n    ...\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1
    assert findings[0].name == "validate_token"
