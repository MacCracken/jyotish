"""Every piece of Cyrius in the README and the guides builds on the bundle without a warning, runs and returns 0: what `cargo test`
did for 1.1.0's documentation.

    python3 -I -B scripts/doc_code.py .              # each ```cyrius block, in build/doc_code/
    python3 -I -B scripts/doc_code.py . --self-test  # a wrong name, a warning and a failed return are each found

A block that has a `main` is a program. Of any other, its functions, structures and constants stand by themselves and the rest is
the body of one. A block runs as it is printed: where it can fail, it returns 1. A block that calls the bridge to falak (ADR 008) has its
three bundles, in the order a consumer's `cyrius.cyml` gives them: falak's, jyotish's, then the bridge's.
"""
import re
import subprocess
import sys
from pathlib import Path

# The compiler's advisory for a program that reads more than 128 KB of tables, which any program of the library's series does (ADR 006).
TABLES = re.compile(r"(?m)^warning: large static data \(.*\n")
BRIDGE = re.compile(r"\b(jyotish_orbital_|JyotishHeliocentricState\b)")
END = "\nvar exit_code = main();\nsys_exit_group(exit_code);\n"


def blocks(text):
    return re.findall(r"(?ms)^[ ]*```cyrius\n(.*?)^[ ]*```$", text)


def program(block):
    """The whole source of a block."""
    head = 'include "dist/jyotish.cyr"\n\n'
    if BRIDGE.search(block):
        head = 'include "lib/falak.cyr"\ninclude "dist/jyotish.cyr"\ninclude "dist/jyotish-orbital.cyr"\n\n'
    if "fn main(" in block:
        return head + block + END
    top, body, inside = [], [], False
    for line in block.split("\n"):
        starts = re.match(r"(fn|struct|const) ", line)
        (top if inside or starts else body).append(line)
        inside = (inside or bool(starts)) and line != "}" and not (starts and line.split("#")[0].rstrip().endswith((";", "}")))
    return head + "\n".join(top) + "\n\nfn main(): i64 {\n    alloc_init();\n" + "\n".join(f"    {x}" if x else x for x in body) \
        + "\n    return 0;\n}\n" + END


def wrong(root, name, block):
    """Why a block is refused, or nothing."""
    out = root / "build" / "doc_code"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.cyr").write_text(program(block), encoding="utf-8")
    exe = f"build/doc_code/{name}"
    made = subprocess.run(["cyrius", "build", f"{exe}.cyr", exe], cwd=root, capture_output=True, text=True)
    said = TABLES.sub("", made.stdout + made.stderr)
    if made.returncode or re.search(r"warning|error", said):
        return "does not build cleanly:\n" + said
    ran = subprocess.run([f"./{exe}"], cwd=root, capture_output=True, text=True, timeout=60)
    return f"returned {ran.returncode}" if ran.returncode else ""


def main(argv):
    root = Path(argv[1] if len(argv) > 1 else ".").resolve()
    if "--self-test" in argv:
        cases = {"good": ("var x: f64 = jyotish_gmst_degrees(JYOTISH_J2000_0);\nif (x < 0.0) { return 1; }", True),
                 "name": ("jyotish_gsmt_degrees(JYOTISH_J2000_0);", False), "warned": ("var at = 0;\nvar v: *JyotishEclipse = at;", False), "failed": ("return 1;", False),
                 "split": ("const TWO = 2;     # said so\nfn two(): i64 {\n    return TWO;\n}\nreturn two() - 2;", True),
                 "tables": ("var x: f64 = jyotish_moon_longitude(JYOTISH_J2000_0);\nif (x < 0.0) { return 1; }", True),
                 "bridge": ("var days: f64 = jyotish_orbital_period_days(1.0);\nif (days < 365.0) { return 1; }", True)}
        bad = [n for n, (b, good) in cases.items() if bool(wrong(root, f"self-{n}", b)) == good]
        print(f"doc_code --self-test: {len(cases) - len(bad)} of {len(cases)} cases pass" + "".join(f"; not {n}" for n in bad))
        return 1 if bad else 0
    count = problems = 0
    for f in (root / "README.md", *sorted((root / "docs" / "guides").glob("*.md"))):
        for k, block in enumerate(blocks(f.read_text(encoding="utf-8")), 1):
            count += 1
            why = wrong(root, f"{f.stem}-{k}", re.sub(r"(?m)^" + re.match(r" *", block)[0], "", block))
            if why:
                problems += 1
                print(f"  {f.relative_to(root)}, block {k}: {why}")
    print(f"doc code: {count} blocks, {problems} problems")
    return 1 if problems or not count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
