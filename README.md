# MisNomer 🔍

**Catch every semantically misleading identifier and dishonest comment before they lead you astray.**

MisNomer detects *semantic deception* in code — functions whose names promise one thing but whose bodies deliver another. A `validate_email` that only calls `.strip()`. A comment saying "sort ascending" guarding a `reverse=True`. A `delete_user` that just prints hello.

Existing linters check *style* (snake_case vs camelCase). MisNomer checks *honesty*.

---

## Installation

```bash
pip install misnomer
```

Or install from source:

```bash
git clone https://github.com/your-org/misnomer.git
cd misnomer
pip install -e .
```

---

## Quick Start

Scan a directory in one command:

```bash
misnomer scan ./src
```

**Example:** Given this function in `app.py`:

```python
def validate_email(email):
    """Validate the given email address."""
    return email.strip()
```

MisNomer will report:

```
⚠️  Found 1 suspect(s):

  app.py:1 — validate_email (score: 0.00)
    └─ Name implies 'validate' but body lacks: assert, check, error, if, match, raise, valid
```

The **score** ranges from `0.0` (complete mismatch) to `1.0` (name matches body perfectly). Any function scoring below the threshold (default `0.5`) is flagged.

---

## How It Works

```mermaid
flowchart TD
    A["📄 Source File (.py)"] --> B["🌳 AST Parsing"]
    B --> C["🔍 Extract Functions"]
    C --> D["✂️ Tokenize Names"]
    C --> E["📝 Docstring Analysis"]
    D --> F["🗺️ Intent Mapping"]
    E --> F
    F --> G["📊 Score Alignment"]
    G --> H{"Score < Threshold?"}
    H -->|Yes| I["⚠️ Report Finding"]
    H -->|No| J["✅ Pass"]
    I --> K["📋 Output (text / JSON / SARIF)"]
```

1. **Extract** — Parses Python source with `ast` to collect every function's name, docstring, and body.
2. **Tokenize** — Splits identifiers (`validate_email` → `["validate", "email"]`) and extracts body tokens.
3. **Score** — Maps name verbs to expected code patterns via an intent keyword map. If `validate` appears in the name but the body contains no `if`, `raise`, `assert`, or `check` — that's a mismatch.
4. **Docstring Check** — Detects contradictions like "ascending" in docstring + `reverse=True` in code.
5. **Report** — Outputs findings as human-readable text, JSON, or SARIF.

---

## CLI Reference

### Subcommands

| Subcommand | Description |
|------------|-------------|
| `scan`     | Scan files or directories for semantically misleading names |

### Arguments and Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `path` | `PATH` | *(required)* | File or directory to scan |
| `--threshold` | `float` | `0.5` | Alignment score threshold (0.0–1.0). Functions scoring below this are flagged. |
| `--format` | `text\|json\|sarif` | `text` | Output format. `text` for human-readable, `json` for structured data, `sarif` for GitHub Code Scanning. |
| `--output` | `PATH` | `stdout` | Write output to a file instead of stdout. |
| `--diff` | flag | `false` | Only scan files changed in the current git diff. |
| `--base-ref` | `string` | `main` | Git ref to diff against when `--diff` is used. |
| `--lang` | `string` | `python` | Language to scan. Currently only `python` is supported. |
| `--ignore` | `string` | `""` | Comma-separated glob patterns to ignore (e.g., `tests/*,vendor/*`). |

### Usage Examples

```bash
# Scan a single file
misnomer scan app.py

# Scan a directory with a lower threshold (more sensitive)
misnomer scan ./src --threshold 0.3

# Output as JSON
misnomer scan ./src --format json

# Output as SARIF for GitHub Code Scanning
misnomer scan ./src --format sarif --output results.sarif

# Only scan changed files against main branch
misnomer scan . --diff --base-ref main

# Ignore test and vendor directories
misnomer scan ./src --ignore "tests/*,vendor/*"
```

---

## Configuration

MisNomer supports a `.misnomerrc.yaml` configuration file in the project root. CLI flags override config values.

```yaml
# .misnomerrc.yaml

# Alignment score threshold (0.0–1.0)
threshold: 0.4

# Language to scan
language: python

# Paths to ignore (glob patterns)
ignored_paths:
  - "tests/*"
  - "vendor/*"
  - "docs/*"
  - "**/migrations/*"

# Suppress specific rules by intent verb
suppress_rules:
  - "convert"    # Too many false positives on converter helpers
  - "read"       # Custom read wrappers are fine

# Custom intent mappings (extend or override built-in map)
custom_intents:
  authenticate:
    - "token"
    - "session"
    - "login"
    - "password"
    - "credential"
  sanitize:
    - "escape"
    - "strip"
    - "clean"
    - "replace"
    - "regex"
```

---

## Suppress False Positives

### Inline Marker

Add `# misnomer: ignore` at the end of the `def` line to suppress a single function:

```python
def validate_email(email):  # misnomer: ignore
    """This is intentionally simplified for demo purposes."""
    return email.strip()
```

MisNomer will skip any function whose `def` line contains the `# misnomer: ignore` comment.

### `.misnomerignore` File

Create a `.misnomerignore` file in the project root to suppress by function name pattern or file path (one pattern per line, `#` for comments):

```
# Ignore all test helpers
test_*

# Ignore specific functions by name
my_custom_validate
legacy_sort_*

# Ignore entire files by path
src/legacy/*.py
scripts/one_off_*.py
```

Patterns support shell-style wildcards (`*`, `?`, `**`).

---

## CI Integration

### GitHub Actions

Add MisNomer as a PR check and upload results as SARIF to GitHub Code Scanning:

```yaml
# .github/workflows/misnomer.yml
name: MisNomer Scan

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  security-events: write

jobs:
  misnomer:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install MisNomer
        run: pip install misnomer

      - name: Run MisNomer scan
        run: misnomer scan ./src --format sarif --output misnomer-results.sarif

      - name: Upload SARIF to GitHub
        uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: misnomer-results.sarif
          category: misnomer
```

### GitLab CI

```yaml
# .gitlab-ci.yml (add this job to your pipeline)
misnomer-scan:
  stage: test
  image: python:3.11-slim
  before_script:
    - pip install misnomer
  script:
    - misnomer scan ./src --format json --output misnomer-results.json
    - misnomer scan ./src --threshold 0.5
  artifacts:
    paths:
      - misnomer-results.json
    reports:
      codequality: misnomer-results.json
    when: always
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

---

## Example Output

### Text (default)

```
⚠️  Found 2 suspect(s):

  app.py:12 — validate_email (score: 0.00)
    └─ Name implies 'validate' but body lacks: assert, check, error, if, match, raise, valid

  app.py:31 — sort_prices (score: 0.00)
    └─ Docstring says ascending but code sorts descending
```

### JSON

```bash
misnomer scan app.py --format json
```

```json
[
  {
    "name": "validate_email",
    "line": 12,
    "file": "app.py",
    "score": 0.0,
    "reason": "Name implies 'validate' but body lacks: assert, check, error, if, match, raise, valid"
  }
]
```

### SARIF

```bash
misnomer scan app.py --format sarif
```

SARIF output is compatible with [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) and can be uploaded directly via the `github/codeql-action/upload-sarif` action.

---

## Examples Directory

The [`docs/examples/`](docs/examples/) directory contains reference files for learning and testing:

| File | Description |
|------|-------------|
| [`misleading_functions.py`](docs/examples/misleading_functions.py) | 5 typical functions with names that don't match their bodies |
| [`good_naming.py`](docs/examples/good_naming.py) | The same 5 functions rewritten with honest implementations |
| [`expected_output.txt`](docs/examples/expected_output.txt) | Expected MisNomer output when scanning `misleading_functions.py` |

Try it yourself:

```bash
# Scan the misleading examples — should flag all 5 functions
misnomer scan docs/examples/misleading_functions.py

# Scan the good examples — should produce no findings
misnomer scan docs/examples/good_naming.py

# Verify misleading_functions.py is valid Python
python -c "import ast; ast.parse(open('docs/examples/misleading_functions.py').read())"
```

---

## Contributing

1. Fork the repo
2. Create a feature branch
3. Add tests for any new functionality — run `pytest` to verify
4. Open a PR

## License

MIT
