"""Regression tests for evidence URL validation (steward review, Dec 2026).

Run: python3 test_url_validation.py
Extracts the validation methods via AST so no GenLayer runtime is needed.
"""
import ast
import pathlib
import sys

SRC = pathlib.Path(__file__).parent / "flood_guard_v2.py"


def load():
    tree = ast.parse(SRC.read_text())
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "FloodGuard":
            funcs = [n for n in node.body if isinstance(n, ast.FunctionDef)
                     and n.name in {"_evidence_host", "_is_official_evidence_url"}]
            ns = {}
            exec(compile(ast.Module(body=funcs, type_ignores=[]), str(SRC), "exec"), ns)
            return ns
    raise AssertionError("contract class not found")


class Dummy:
    OFFICIAL_EVIDENCE_DOMAINS = ("bmkg.go.id", "bnpb.go.id")


m = load()
d = Dummy()
d._evidence_host = lambda url: m["_evidence_host"](d, url)
check = lambda url: m["_is_official_evidence_url"](d, url)

CASES = [
    # Official host in user information must not authorize a different host.
    ("https://bmkg.go.id:443@attacker.example/report", False),
    ("https://bmkg.go.id@attacker.example/report", False),
    ("https://bnpb.go.id:443@attacker.example/report", False),
    ("https://bmkg.go.id.attacker.example/report", False),
    ("https://evilbmkg.go.id/report", False),
    ("http://bmkg.go.id/report", False),
    # Legitimate official evidence URLs still pass.
    ("https://bmkg.go.id/report", True),
    ("https://api.bmkg.go.id/report", True),
    ("https://bnpb.go.id:443/report", True),
]

failures = [(u, check(u), e) for u, e in CASES if check(u) != e]
for url, expected in CASES:
    print(f"{'ok ' if check(url) == expected else 'FAIL'} {url} -> {check(url)}")
print(f"{len(CASES) - len(failures)}/{len(CASES)} passed")
sys.exit(1 if failures else 0)
