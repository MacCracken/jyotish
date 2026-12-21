"""The Rust test ledger (port plan §6, step 5): every test, documentation example and bench of jyotish 1.1.0 is accounted for, and
nothing is deferred silently.

    python3 -I -B scripts/rust_test_ledger.py .             # write docs/development/rust-test-ledger.md
    python3 -I -B scripts/rust_test_ledger.py . --check     # the gate: the ledger is current, and nothing due is unported
    python3 -I -B scripts/rust_test_ledger.py . --complete  # M8: everything is ported, or not carried by an ADR 002 row
    python3 -I -B scripts/rust_test_ledger.py --self-test

The names come from the spec's recorded facts: each `#[test]`, each fenced documentation example as `doc <line>`, and each criterion
bench. A Cyrius test names the Rust tests it ports in its comment, golden rows that replace a test are named the same way where they are
replayed, and a bench names its twin:

    # rust <file of the Rust crate>: <test>, <test>, ...
    # rust benches/benchmarks.rs: <bench>, <bench>, ...

The table in docs/benchmarks-rust-v-cyrius.md lists the spec's benches, name for name. An item is due when its module lands
(scripts/oracle/milestones.py). Due and unported is an error; so is a marker that names nothing of the spec. The held bridge's are not
carried, by ADR 002's row 12, and are counted apart; so is a test of a promise that Rust's types make and the port does not (DROPPED). (falak 2.0.1's script; 1.1.0 has no example programs.)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "oracle"))

import milestones as MS  # noqa: E402
import rustsrc as R  # noqa: E402

LEDGER = Path("docs/development/rust-test-ledger.md")
RECORD = Path("docs/benchmarks-rust-v-cyrius.md")
BENCHES = "benches/benchmarks.rs"
KINDS = ("tests", "examples", "benches")
HELD = "not carried: ADR 002 row 12"
# A test of what Rust's types say and the port has another rule for: ADR 002's row.
DROPPED = {("src/jpl/tests.rs", "spk_file_is_send_and_sync"): 14}
MARK = re.compile(r"^\s*# rust (\S+): (.+)$")


def spec_items():
    """[(file, name, milestone, due)], in the spec's order: the tests, the documentation examples, the benches."""
    out = [(f, t, *MS.of_test(f, t)) for f, t in R.tests()]
    out += [(f, f"doc {n}", *MS.of_test(f, f"doc {n}")) for f, n, info in R.doc_tests() if info != "ignore"]
    return out + [(BENCHES, b, *MS.of_bench(b)) for b in R.benches()]


def kind(file, name):
    return "benches" if file == BENCHES else "examples" if name.startswith("doc ") else "tests"


def markers(texts):
    """{(file, name): "suite:line"} of every marker in {suite: text}. A bench is marked in a .bcyr file, and a test outside one."""
    found = {}
    for suite, text in sorted(texts.items()):
        for n, line in enumerate(text.split("\n"), 1):
            m = MARK.match(line)
            for name in (x.strip() for x in m[2].split(", ")) if m else ():
                if (m[1] == BENCHES) == suite.endswith(".bcyr"):
                    found.setdefault((m[1], name), f"{suite}:{n}")
                else:
                    found.setdefault((m[1], f"{name} (marked in the wrong kind of file)"), f"{suite}:{n}")
    return found


def record_problems(text, benches):
    """What the benchmarks document's table has that the spec has not, or the other way round."""
    rows = re.findall(r"(?m)^\| `([^`]+)` \|", text)
    return [f"{RECORD}: {b} is {'twice in the table' if rows.count(b) > 1 else 'in the table and no bench of the spec' if b in rows else 'missing'}"
            for b in sorted(set(rows) ^ set(benches) | {b for b in rows if rows.count(b) > 1})]


def shown(mark):
    return "—" if mark is None else mark if mark.startswith("not carried") else f"`{mark}`"


def account(items, marks, complete=False):
    """(problems, the ledger's text)."""
    known = {(f, t) for f, t, _, _ in items}
    problems = [f"{where} names {f}: {t}, nothing of the spec" for (f, t), where in marks.items() if (f, t) not in known]
    marks = {(f, t): HELD for f, t, ms, _ in items if ms == "held"} | marks
    marks = {k: f"not carried: ADR 002 row {row}" for k, row in DROPPED.items() if k in known} | marks
    per, done, total, held, dropped = {}, dict.fromkeys(KINDS, 0), dict.fromkeys(KINDS, 0), 0, 0
    for f, t, ms, due in items:
        k, mark = kind(f, t), marks.get((f, t))
        ported = mark is not None and not mark.startswith("not carried")
        c = per.setdefault(ms, {}).setdefault(k, [0, 0])
        c[0] += 1
        c[1] += ported
        total[k] += 1
        done[k] += ported
        held += mark == HELD
        dropped += mark is not None and mark.startswith("not carried") and mark != HELD
        if mark is None and (due or complete):
            problems.append(f"{f}: {t} ({ms}) is due, and nothing ports it")

    def cell(ms, k):
        a, b = per[ms].get(k, (0, 0))
        return f"{b} of {a}" if a else ""
    names = {"tests": "tests", "examples": "documentation examples", "benches": "benches"}
    md = ["# Rust test ledger", "",
          "> Generated by `python3 -I -B scripts/rust_test_ledger.py .`, and gated by `--check` (port plan §6, step 5). Every test of",
          "> jyotish 1.1.0 ports to a Cyrius test or to golden rows, whose comment names it: `# rust <file>: <test>`. A documentation",
          "> example, `doc <line>`, ports the same way, and every bench gets a twin named so too. Each is due when its module lands; the",
          "> integration tests and the documentation examples are due at M8.", "",
          "**" + ", ".join(f"{done[k]} of {total[k]} {names[k]}" for k in KINDS) + " ported**"
          + (f", and {held} held with the falak bridge ([ADR 002](../adr/002-port-api-divergences.md), row 12)" if held else "")
          + (f", and {dropped} not carried (row {', '.join(map(str, sorted(set(DROPPED.values()))))})." if dropped else "."), "",
          "| Milestone | Tests | Documentation examples | Benches |", "|---|---:|---:|---:|",
          *(f"| {m} | " + " | ".join(cell(m, k) for k in KINDS) + " |" for m in MS.ORDER if m in per), "",
          "| File | Name | Milestone | Ported by |", "|---|---|---|---|",
          *(f"| `{f}` | `{t}` | {ms} | {shown(marks.get((f, t)))} |" for f, t, ms, _ in items)]
    return problems, "\n".join(md) + "\n"


def self_test():
    items = [("src/a.rs", "one", "M1", True), ("src/a.rs", "two", "M1", True), ("src/b.rs", "three", "M2", False),
             ("src/a.rs", "doc 7", "M1", True), (BENCHES, "f", "M1", True)]
    suites = {"tests/a.tcyr": "# rust src/a.rs: one, two, doc 7\nfn f() {}\n", "tests/a.bcyr": f"# rust {BENCHES}: f"}
    every = markers(suites)
    assert len(every) == 4 and account(items, every)[0] == [], every
    assert len(account(items, every, complete=True)[0]) == 1                                             # three is not ported yet
    for drop in every:                                                                                    # a test, an example, a bench
        assert len(account(items, {k: v for k, v in every.items() if k != drop})[0]) == 1, drop
    assert len(account(items, every | {("src/a.rs", "four"): "tests/a.tcyr:9"})[0]) == 1
    wrong = markers({"tests/a.tcyr": suites["tests/a.tcyr"] + f"# rust {BENCHES}: f"})                    # a bench in a test file
    assert len(account(items, wrong)[0]) == 2, account(items, wrong)[0]
    text = account(items, every)[1]
    assert "| `src/a.rs` | `two` | M1 | `tests/a.tcyr:1` |" in text and "**2 of 3 tests, 1 of 1 documentation examples, 1 of 1 benches ported**." in text
    bridge = account([*items, ("src/orbital.rs", "kepler", "held", False)], every | {("src/b.rs", "three"): "tests/b.tcyr:1"}, complete=True)
    assert bridge[0] == [] and f"| `src/orbital.rs` | `kepler` | held | {HELD} |" in bridge[1] and "and 1 held" in bridge[1]
    typed = account([*items, (*next(iter(DROPPED)), "M7", True)], every)
    assert typed[0] == [] and "M7 | not carried: ADR 002 row 14 |" in typed[1] and "1 not carried (row 14)." in typed[1], typed
    table = "| `f` | 1 |\n| `g` | 2 |\n"
    assert record_problems(table, ["f", "g"]) == [] and len(record_problems(table, ["h", "g"])) == 2
    assert len(record_problems(table + "| `g` | 3 |\n", ["f", "g"])) == 1
    real = spec_items()
    count = {k: sum(kind(f, t) == k for f, t, *_ in real) for k in KINDS}
    assert count == {"tests": 404, "examples": 114, "benches": 49}, count
    assert len({(f, t) for f, t, *_ in real}) == len(real) and {m for _, _, m, _ in real} == set(MS.ORDER), "milestones"
    unit = {m: sum(ms == m and f.startswith("src/") and kind(f, t) == "tests" for f, t, ms, _ in real) for m in MS.ORDER}
    assert unit == {"M1": 17, "M2": 68, "M3": 22, "M4": 43, "M5": 102, "M6": 92, "M7": 14, "M8": 0, "held": 13}, unit       # the plan's §5
    assert MS.BENCHES.keys() == set(R.benches()) and MS.FILES.keys() == set(R.FILES), "a stale name"
    print("rust_test_ledger --self-test: ok (18 cases)")
    return 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if not argv[1:] or argv[1].startswith("-") or argv[2:] not in ([], ["--check"], ["--complete"]):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    root = Path(argv[1])
    suites = [p for p in sorted((root / "tests").rglob("*")) if p.suffix in (".tcyr", ".cyr", ".fcyr", ".bcyr")]
    items = spec_items()
    marks = markers({str(p.relative_to(root)): p.read_text(encoding="utf-8") for p in suites})
    problems, text = account(items, marks, complete=argv[2:] == ["--complete"])
    problems += record_problems((root / RECORD).read_text(encoding="utf-8"), R.benches())
    if argv[2:]:
        if not (root / LEDGER).exists() or (root / LEDGER).read_text(encoding="utf-8") != text:
            problems.append(f"{LEDGER} is not current (python3 -I -B scripts/rust_test_ledger.py .)")
    else:
        (root / LEDGER).write_text(text, encoding="utf-8")
    for p in problems:
        print("  " + p)
    due, held = sum(d for *_, d in items), sum(ms == "held" for *_, ms, _ in items)
    print(f"rust test ledger: {len(items)} tests, examples and benches, {sum((f, t) in marks for f, t, *_ in items)} ported, {held} held, {due} due; "
          f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
