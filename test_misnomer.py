"""Tests for MisNomer semantic mismatch detector."""
import pytest
from misnomer import (
    extract_functions,
    compute_score,
    scan,
    to_sarif,
    tokenize_name,
    FuncInfo,
)


# ---------------------------------------------------------------------------
# extract_functions — basic parsing
# ---------------------------------------------------------------------------

def test_extract_functions_basic():
    source = (
        'def validate_email(email):\n'
        '    """Validate email."""\n'
        '    return email.strip()\n'
        '\n'
        'def add(a, b):\n'
        '    return a + b\n'
    )
    funcs = extract_functions(source)
    assert len(funcs) == 2
    assert funcs[0].name == "validate_email"
    assert funcs[0].docstring == "Validate email."
    assert funcs[1].name == "add"
    assert funcs[1].lineno == 5


def test_extract_functions_empty_source():
    funcs = extract_functions("")
    assert funcs == []


def test_extract_functions_pass_body():
    source = "def placeholder():\n    pass\n"
    funcs = extract_functions(source)
    assert len(funcs) == 1
    assert funcs[0].name == "placeholder"


def test_extract_functions_docstring_only():
    source = 'def stub():\n    """Just a stub."""\n'
    funcs = extract_functions(source)
    assert len(funcs) == 1
    assert funcs[0].docstring == "Just a stub."


# ---------------------------------------------------------------------------
# tokenize_name
# ---------------------------------------------------------------------------

def test_tokenize_name_snake_case():
    assert tokenize_name("validate_email") == ["validate", "email"]
    assert tokenize_name("get_user_by_id") == ["get", "user", "by", "id"]
    assert tokenize_name("x") == []


def test_tokenize_name_camel_case():
    tokens = tokenize_name("validateEmail")
    assert "validate" in tokens
    assert "email" in tokens


@pytest.mark.parametrize("name,expected", [
    ("delete_user", ["delete", "user"]),
    ("save_file", ["save", "file"]),
    ("count_items", ["count", "items"]),
])
def test_tokenize_name_parametrized(name, expected):
    assert tokenize_name(name) == expected


# ---------------------------------------------------------------------------
# Scenario 1: Misleading function name → flagged as suspect
# ---------------------------------------------------------------------------

def test_misleading_function_name_flagged_as_suspect():
    """validate_email that only does s.strip() must be flagged with score < 0.5."""
    source = "def validate_email(s):\n    return s.strip()\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1
    assert findings[0].name == "validate_email"
    assert findings[0].score < 0.5
    assert "validate" in findings[0].reason.lower()


@pytest.mark.parametrize("func_name,body,intent_verb", [
    ("validate_email", "return s.strip()", "validate"),
    ("delete_user", "print('hello')", "delete"),
    ("save_data", "return len(data)", "save"),
    ("send_notification", "return x + 1", "send"),
])
def test_misleading_names_parametrized(func_name, body, intent_verb):
    source = f"def {func_name}(s):\n    {body}\n"
    findings = scan(source, "test.py", threshold=0.5)
    flagged = [f for f in findings if f.name == func_name]
    assert len(flagged) >= 1, f"{func_name} should be flagged as suspect"
    assert flagged[0].score < 0.5


# ---------------------------------------------------------------------------
# Scenario 2: Honest function name → not flagged
# ---------------------------------------------------------------------------

def test_honest_strip_whitespace_not_flagged():
    """strip_whitespace doing s.strip() is honest — score >= 0.5, not flagged."""
    source = "def strip_whitespace(s):\n    return s.strip()\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) == 0


def test_honest_validate_with_checks():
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


def test_honest_delete_with_remove():
    source = (
        "def delete_file(path):\n"
        "    import os\n"
        "    os.remove(path)\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) == 0


def test_honest_sort_ascending():
    source = (
        "def sort_prices(prices):\n"
        '    """Sort prices in ascending order."""\n'
        "    return sorted(prices)\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) == 0


# ---------------------------------------------------------------------------
# Scenario 3: Comment / docstring contradiction
# ---------------------------------------------------------------------------

def test_sort_docstring_ascending_but_code_descending():
    """Docstring says ascending but code uses reverse=True."""
    source = (
        "def sort_prices(prices):\n"
        '    """Sort prices in ascending order."""\n'
        "    return sorted(prices, reverse=True)\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1
    flagged = [f for f in findings if f.name == "sort_prices"]
    assert len(flagged) >= 1


def test_comment_code_contradiction_ascending_vs_reverse():
    """Inline comment says ascending but code sorts descending."""
    source = (
        "def sort_items(items):\n"
        "    # sort by price ascending\n"
        "    return sorted(items, reverse=True)\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1


# ---------------------------------------------------------------------------
# Scenario 4: Variable naming deception
# ---------------------------------------------------------------------------

def test_variable_naming_deception_user_count():
    """Variable user_count = len(data_bytes) — semantically counts bytes, not users."""
    source = (
        "def validate_user_count(data_bytes):\n"
        "    user_count = len(data_bytes)\n"
        "    return user_count\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1


# ---------------------------------------------------------------------------
# Scenario 5: Suppress marker — # misnomer: ignore
# ---------------------------------------------------------------------------

def test_suppress_marker_inline_ignores_finding():
    """Function with # misnomer: ignore should not appear in results."""
    source = (
        "def validate_email(s):  # misnomer: ignore\n"
        "    return s.strip()\n"
    )
    findings = scan(source, "test.py", threshold=0.5)
    flagged = [f for f in findings if f.name == "validate_email"]
    assert len(flagged) == 0


def test_suppress_marker_absent_still_flags():
    """Without suppress marker, misleading function is still flagged."""
    source = "def validate_email(s):\n    return s.strip()\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert len(findings) >= 1
    assert findings[0].name == "validate_email"


# ---------------------------------------------------------------------------
# Scenario 6: Edge cases — pass / docstring-only / empty
# ---------------------------------------------------------------------------

def test_pass_function_no_crash():
    """Function body is just `pass` — should not crash."""
    source = "def placeholder():\n    pass\n"
    findings = scan(source, "test.py", threshold=0.5)
    assert isinstance(findings, list)


def test_docstring_only_function_no_crash():
    """Function body is only a docstring — should not crash."""
    source = 'def stub():\n    """Just a stub."""\n'
    findings = scan(source, "test.py", threshold=0.5)
    assert isinstance(findings, list)


def test_empty_source_no_crash():
    findings = scan("", "test.py", threshold=0.5)
    assert findings == []


def test_pass_function_returns_reasonable_default():
    """pass-only body should return a score, not blow up."""
    source = "def validate_something():\n    pass\n"
    funcs = extract_functions(source)
    assert len(funcs) == 1
    result = compute_score(funcs[0])
    if isinstance(result, tuple):
        score = result[0]
    else:
        score = result
    assert isinstance(score, (int, float))


# ---------------------------------------------------------------------------
# Scenario 7: Configurable threshold
# ---------------------------------------------------------------------------

def test_threshold_high_flags_more_functions():
    """threshold=0.9 should flag more functions than threshold=0.5."""
    source = (
        "def sort_items(items):\n"
        "    return sorted(items)\n"
        "\n"
        "def validate_input(data):\n"
        "    if not data:\n"
        "        raise ValueError('empty')\n"
        "    return True\n"
    )
    findings_default = scan(source, "test.py", threshold=0.5)
    findings_strict = scan(source, "test.py", threshold=0.9)
    assert len(findings_strict) >= len(findings_default)


def test_threshold_zero_flags_nothing():
    """threshold=0.0 means score must be < 0.0, so nothing is flagged."""
    source = "def validate_email(s):\n    return s.strip()\n"
    findings = scan(source, "test.py", threshold=0.0)
    assert len(findings) == 0


def test_threshold_one_flags_everything_with_intent():
    """threshold=1.0 — any function with a known intent verb should be flagged
    unless it scores a perfect 1.0."""
    source = "def validate_email(s):\n    return s.strip()\n"
    findings = scan(source, "test.py", threshold=1.0)
    assert len(findings) >= 1


# ---------------------------------------------------------------------------
# to_sarif output structure
# ---------------------------------------------------------------------------

def test_to_sarif_returns_valid_structure():
    source = "def validate_email(s):\n    return s.strip()\n"
    findings = scan(source, "test.py", threshold=0.5)
    sarif = to_sarif(findings)
    assert isinstance(sarif, dict)
    assert "runs" in sarif
    assert isinstance(sarif["runs"], list)


def test_to_sarif_empty_findings():
    sarif = to_sarif([])
    assert isinstance(sarif, dict)
    assert "runs" in sarif
