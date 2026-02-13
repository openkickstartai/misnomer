# MisNomer 🔍

**Catch every semantically misleading identifier and dishonest comment before they lead you astray.**

MisNomer detects *semantic deception* in code — functions whose names promise one thing but whose bodies deliver another. A `validate_email` that only calls `.strip()`. A comment saying "sort ascending" guarding a `reverse=True`. A `delete_user` that just prints hello.

Existing linters check *style* (snake_case vs camelCase). MisNomer checks *honesty*.

## Installation

```bash
git clone https://github.com/your-org/misnomer.git
cd misnomer
pip install -r requirements.txt
```

## Quick Start

```bash
# Scan a single file
python main.py scan app.py

# Scan a directory
python main.py scan ./src

# Output as SARIF (for GitHub Code Scanning)
python main.py scan ./src --format sarif

# Output as JSON
python main.py scan ./src --format json

# Adjust sensitivity (0.0–1.0, default 0.5)
python main.py scan ./src --threshold 0.3
```

## How It Works

1. **Extract** — Parses Python source with `ast` to collect every function's name, docstring, and body.
2. **Tokenize** — Splits identifiers (`validate_email` → `["validate", "email"]`) and extracts body tokens.
3. **Score** — Maps name verbs to expected code patterns via an intent keyword map. If `validate` appears in the name but the body contains no `if`, `raise`, `assert`, or `check` — that's a mismatch.
4. **Docstring Check** — Detects contradictions like "ascending" in docstring + `reverse=True` in code.
5. **Report** — Outputs findings as human-readable text, JSON, or SARIF.

## Example Output

```
⚠️  Found 2 suspect(s):

  app.py:12 — validate_email (score: 0.00)
    └─ Name implies 'validate' but body lacks: assert, check, error, if

  app.py:31 — sort_prices (score: 0.00)
    └─ Docstring says ascending but code sorts descending
```

## Supported Intent Verbs

`validate`, `verify`, `check`, `save`, `delete`, `remove`, `sort`, `count`, `fetch`, `parse`, `send`, `calculate`, `filter`, `search`, `update`, `create`, `encrypt`, `read`, `write`, `convert`

## Running Tests

```bash
pytest test_misnomer.py -v
```

## CI Integration

SARIF output integrates directly with GitHub Code Scanning:

```yaml
- run: python main.py scan ./src --format sarif > results.sarif
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: results.sarif
```

## Design Principles

- **Zero external dependencies** for core analysis — only Python stdlib
- **Deterministic** — no model downloads, no network calls, same input → same output
- **Fast** — AST parsing + keyword matching, not ML inference
- **Extensible** — add new intent verbs to `INTENT_MAP` in `misnomer.py`

## License

MIT
