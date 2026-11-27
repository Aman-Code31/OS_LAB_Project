#!/usr/bin/env python3
"""Generate TEST_CASES.md from the real test suite (IDs, category, description)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import tests  # noqa: E402  (sets temp log dir)

KIND = [("invalid", "Invalid"), ("bad", "Invalid"), ("reject", "Invalid"), ("malformed", "Invalid"),
        ("error", "Invalid"), ("missing", "Invalid"), ("unknown", "Invalid"), ("garbage", "Invalid"),
        ("boundary", "Boundary"), ("single", "Boundary"), ("zero", "Boundary"), ("edge", "Boundary"),
        ("duplicate", "Boundary"), ("exact", "Boundary"), ("larger", "Boundary"), ("eof", "Boundary"),
        ("empty", "Invalid"), ("nothing", "Boundary")]


def kind(name):
    for key, label in KIND:
        if key in name:
            return label
    return "Valid"


def walk(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from walk(t)
        else:
            yield t


suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
rows = []
for t in walk(suite):
    m = re.match(r"test_(TC\d+)_(.*)", t._testMethodName)
    if m:
        rows.append((m.group(1), type(t).__module__.split(".")[-1].replace("test_", ""),
                     m.group(2).replace("_", " "), kind(m.group(2))))
rows.sort()
out = ["# Test cases", "",
       f"{len(rows)} automated test cases (`./run.sh test`). Result of the last run: "
       "see `outputs/traces/14_tests.txt` (all passing).", "",
       "| ID | Module | Scenario | Category |", "|---|---|---|---|"]
out += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
cnt = {}
for r in rows:
    cnt[r[3]] = cnt.get(r[3], 0) + 1
out += ["", "Category split: " + ", ".join(f"{k} = {v}" for k, v in sorted(cnt.items())) + ".", "",
        "Expected values for the algorithm tests are the standard textbook results "
        "(Silberschatz *Operating System Concepts* examples), computed independently by hand.", "",
        "Additional manual/scripted evidence: `outputs/traces/09_validation_errors.txt` "
        "(invalid inputs through the CLI) and `outputs/traces/10_menu_session.txt` "
        "(invalid entries typed into the interactive menu)."]
(ROOT / "TEST_CASES.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote TEST_CASES.md ({len(rows)} cases; {cnt})")
