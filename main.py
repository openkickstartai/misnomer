"""MisNomer CLI — scan Python files for semantically misleading names."""
import argparse
import json
import sys
from pathlib import Path
from misnomer import scan, to_sarif


def scan_path(path: Path, threshold: float):
    findings = []
    targets = [path] if path.is_file() else sorted(path.rglob("*.py"))
    for f in targets:
        if f.suffix != ".py":
            continue
        try:
            source = f.read_text(encoding="utf-8")
            findings.extend(scan(source, str(f), threshold))
        except (SyntaxError, UnicodeDecodeError) as exc:
            print(f"  ⚠ Skipping {f}: {exc}", file=sys.stderr)
    return findings


def main():
    parser = argparse.ArgumentParser(
        prog="misnomer",
        description="Detect semantically misleading function names and comments",
    )
    parser.add_argument("command", choices=["scan"], help="Command to execute")
    parser.add_argument("path", type=Path, help="File or directory to scan")
    parser.add_argument(
        "--threshold", type=float, default=0.5,
        help="Alignment score threshold 0.0-1.0 (default: 0.5)",
    )
    parser.add_argument(
        "--format", dest="fmt", choices=["text", "json", "sarif"],
        default="text", help="Output format (default: text)",
    )
    args = parser.parse_args()
    if not args.path.exists():
        print(f"Error: {args.path} does not exist", file=sys.stderr)
        sys.exit(2)
    findings = scan_path(args.path, args.threshold)
    if args.fmt == "sarif":
        print(json.dumps(to_sarif(findings), indent=2))
    elif args.fmt == "json":
        rows = [{"name": f.name, "line": f.lineno, "file": f.filepath,
                 "score": f.score, "reason": f.reason} for f in findings]
        print(json.dumps(rows, indent=2))
    else:
        if not findings:
            print("✅ No semantic mismatches found.")
        else:
            print(f"⚠️  Found {len(findings)} suspect(s):\n")
            for f in findings:
                print(f"  {f.filepath}:{f.lineno} — {f.name} (score: {f.score:.2f})")
                print(f"    └─ {f.reason}\n")
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()
