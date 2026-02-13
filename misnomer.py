"""MisNomer — semantic mismatch detector for code names and comments."""
import ast
import re
import json
from dataclasses import dataclass
from typing import List

INTENT_MAP = {
    "validate": {"if", "raise", "assert", "error", "valid", "check", "match"},
    "verify": {"if", "raise", "assert", "error", "check", "valid", "bool"},
    "check": {"if", "raise", "assert", "return", "bool", "error"},
    "save": {"write", "open", "file", "insert", "commit", "dump", "store"},
    "delete": {"delete", "remove", "del", "drop", "unlink", "destroy"},
    "remove": {"delete", "remove", "del", "drop", "pop", "unlink"},
    "sort": {"sort", "sorted", "key", "compare", "order", "reverse"},
    "count": {"count", "len", "sum", "total", "size", "num"},
    "fetch": {"request", "get", "query", "http", "url", "response"},
    "parse": {"split", "match", "regex", "json", "token", "parse"},
    "send": {"send", "post", "request", "socket", "emit", "mail"},
    "calculate": {"sum", "add", "multiply", "divide", "math", "result"},
    "filter": {"filter", "if", "match", "exclude", "include", "where"},
    "search": {"search", "find", "match", "query", "index", "lookup"},
    "update": {"update", "set", "modify", "change", "alter", "patch"},
    "create": {"create", "new", "init", "insert", "make", "build"},
    "encrypt": {"encrypt", "cipher", "hash", "key", "aes", "hmac"},
    "read": {"read", "open", "file", "load", "input", "get"},
    "write": {"write", "open", "file", "save", "output", "dump"},
    "convert": {"convert", "transform", "map", "cast", "int", "float"},
}


@dataclass
class FuncInfo:
    name: str
    docstring: str
    body_src: str
    lineno: int
    filepath: str = ""


@dataclass
class Finding:
    name: str
    lineno: int
    filepath: str
    score: float
    reason: str


def extract_functions(source: str, filepath: str = "<stdin>") -> List[FuncInfo]:
    tree = ast.parse(source)
    funcs = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        doc = ast.get_docstring(node) or ""
        stmts = node.body[1:] if doc else node.body
        body_src = "\n".join(ast.unparse(s) for s in stmts) if stmts else ""
        funcs.append(FuncInfo(node.name, doc, body_src, node.lineno, filepath))
    return funcs


def tokenize_name(name: str) -> List[str]:
    parts = re.sub(r"([A-Z])", r"_\1", name).lower().split("_")
    return [p for p in parts if p and len(p) > 1]


def tokenize_body(body: str) -> set:
    return set(re.findall(r"[a-zA-Z_]\w*", body.lower()))


def compute_score(func: FuncInfo) -> Finding:
    name_tokens = tokenize_name(func.name)
    body_tokens = tokenize_body(func.body_src)
    max_concern = 0.0
    reasons = []
    for token in name_tokens:
        if token in INTENT_MAP:
            expected = INTENT_MAP[token]
            if not (expected & body_tokens):
                max_concern = 1.0
                hints = ", ".join(sorted(expected)[:4])
                reasons.append(f"Name implies '{token}' but body lacks: {hints}")
    if func.docstring:
        dl = func.docstring.lower()
        bs = func.body_src.replace(" ", "").lower()
        if "ascending" in dl and "reverse=true" in bs:
            max_concern = 1.0
            reasons.append("Docstring says ascending but code sorts descending")
        if "descending" in dl and "sorted(" in func.body_src and "reverse=True" not in func.body_src:
            max_concern = 1.0
            reasons.append("Docstring says descending but code may sort ascending")
    score = round(1.0 - max_concern, 2)
    return Finding(func.name, func.lineno, func.filepath, score, "; ".join(reasons) or "OK")


def scan(source: str, filepath: str = "<stdin>", threshold: float = 0.5) -> List[Finding]:
    funcs = extract_functions(source, filepath)
    return [f for f in (compute_score(fn) for fn in funcs) if f.score < threshold]


def to_sarif(findings: List[Finding]) -> dict:
    results = []
    for f in findings:
        results.append({
            "ruleId": "misnomer/semantic-mismatch", "level": "warning",
            "message": {"text": f.reason},
            "locations": [{"physicalLocation": {
                "artifactLocation": {"uri": f.filepath},
                "region": {"startLine": f.lineno},
            }}],
        })
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "MisNomer", "version": "0.1.0",
            "rules": [{"id": "misnomer/semantic-mismatch",
                "shortDescription": {"text": "Name/comment does not match implementation"}}]}},
            "results": results}],
    }
