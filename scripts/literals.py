"""Every float literal in src/ has the binary64 value of a literal in its Rust counterpart (port plan §6).

    python3 -I -B scripts/literals.py --check .       # every src/*.cyr against the spec's facts, for a part at work
    python3 -I -B scripts/literals.py --complete .    # the gate: also, every literal of the spec is in src/, or DROPPED says which row dropped it
    python3 -I -B scripts/literals.py --self-test     # the checker catches each kind of slip it is for

Cyrius has no exponent form, so the spec's exponent literals are rewritten positionally, where a dropped or an extra zero
is easy to miss and still compiles. A hand-written module names its spec files in a header line:

    # spec: sun.rs, coords.rs

Each of its float literals must then round to the same binary64 as a literal of those files: of the Rust fn it ports, when
the Cyrius fn's name ends with that fn's name (`jyotish_physical_phase_angle` ports `phase_angle`) or surface_parity.py gives it
that name (`jyotish_moon_longitude` ports `lunar_longitude`), and otherwise of any fn or const in the files. A literal the port
needs and the spec does not spell, as in a formula ADR 002 repairs, carries `# lit: <reason>` on its line. A module with no Rust text says so instead, `# own: <reason>`, and each of its literals must be exact: the
decimal is the binary64, with nothing rounded. Files gen.py writes are its own to check. The spec comes from the record
(spec_facts.txt). The checker is falak 2.0.1's scripts/literals.py, adapted.
"""
import re
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "oracle"))

import gen  # noqa: E402
import mpfr_ref as M  # noqa: E402
import rustsrc as R  # noqa: E402
sys.path.insert(1, str(HERE))
import surface_parity  # noqa: E402

NAMED = surface_parity.ported_names()
REGISTER = HERE.parent / "docs" / "adr" / "002-port-api-divergences.md"
# The literals of the spec that the port has not, by the function they are in: (which, ADR 002's accuracy row that replaced its formula, or a
# sentence that says where they went).
DROPPED = {
    ("aberration.rs", "annual_aberration"): (["0.016708634", "0.016708634"], "A7"),
    ("apparent.rs", "planet_aberrated"): (["1e-6"], "A13"),
    ("apparent.rs", "moon_light_time_corrected"): (["384400.0", "299792.458", "86400.0"], "the generated constant MEAN_TAU is their quotient"),
    ("calendar.rs", "gmst_degrees"): (["280.46061837", "360.98564736629", "1.0", "38710000.0", "0.000387933"], "A8"),
    ("coords.rs", "ecliptic_to_equatorial"): (["1.0", "1.0"], "A16"),
    ("event.rs", "synodic_search_span"): (["1.15"], "A20"),
    ("house.rs", "placidus_cusp"): (["1e-12"], "A14"),
    ("nutation.rs", "precess_ecliptic_from_j2000"): (["1.0", "1.0"], "A16"),
    ("orbital.rs", "orbital_period_days"): (["1.5", "365.256363"], "A26"),
    ("orbital.rs", "orbital_velocity_km_s"): (["2.0"], "falak_vis_viva has the formula (ADR 008)"),
    ("nutation.rs", "precession_equatorial_meeus"): (["0.6406161", "0.0000839", "0.0000050", "0.6406161", "0.0003041", "0.0000051", "0.5567530", "0.0001185",
                                                      "0.0000116"], "A8"),
    ("parallax.rs", "Observer::geocentric_params"): (["0.99664719", "0.99664719"], "A8"),
    ("phenomena.rs", "golden_section_max"): (["0.618033988749895"], "A15"),
    ("phenomena.rs", "next_conjunction"): (["360.0"], "coords.cyr's _jyotish_half_turn has it"),
    ("physical.rs", "apparent_diameter"): (["206265.0", "206265.0", "206265.0"], "A8"),
    ("riseset.rs", "DayContext::hour_angle_dec"): (["360.985647"], "A5"),
}

_FLOAT = re.compile(r"(?<![\w.])\d[\d_]*\.\d[\d_]*(?![\w.])")
_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')


def cyr_literals(text):
    """[(line number, fn name or "", literal text, the line's comment)] of a Cyrius file's float literals."""
    out, fn = [], ""
    for n, line in enumerate(text.splitlines(), 1):
        code = _STRING.sub('""', line)
        code, _, comment = code.partition("#")
        m = re.match(r"\s*(?:public |private |pub )?(?:const )?fn (\w+)", code)
        if m:
            fn = m.group(1)
        out += [(n, fn, t, comment.strip()) for t in _FLOAT.findall(code)]
        if line.startswith("}"):
            fn = ""
    return out


def value(text):
    return M.bits(M.from_decimal(text.replace("_", "").lstrip("-")))


def spec_literals(files):
    """({fn's last name: the set of its literals' bits}, the bits of every literal and const of the files)."""
    by_fn, every = {}, set()
    for f in files:
        for owner, texts in R.float_literals(f).items():
            by_fn.setdefault(owner.split("::")[-1], set()).update(map(value, texts))
            every.update(map(value, texts))
        for *_, texts in R.consts(f):
            every.update(map(value, texts or []))
    return by_fn, every


def ported_fn(cyr_fn, names):
    """The Rust fn a Cyrius fn is named after: the one the surface gate names it for, or the longest one its name ends with, after an underscore."""
    if NAMED.get(cyr_fn) in names:
        return NAMED[cyr_fn]
    hits = [r for r in names if cyr_fn.endswith("_" + r)]
    return max(hits, key=len) if hits else None


def check_module(name, text, spec=None):
    """The problems of one hand-written file, and the literal bits it uses. `spec` stands in for the record in tests."""
    problems = []
    lits = cyr_literals(text)
    used = {value(t) for _, _, t, _ in lits}
    if re.search(r"^# own: \S", text, re.M):
        for n, _, t, _ in lits:
            if Fraction(t.replace("_", "")) != Fraction(M.from_decimal(t.replace("_", ""))):
                problems.append(f"{name}:{n}: {t} is not a binary64 exactly, in a file of its own literals")
        return problems, used
    m = re.search(r"^# spec: (.+)$", text, re.M)
    files = [f.strip() for f in m.group(1).split(",")] if m else []
    if spec is None and any(f not in R.FILES for f in files):
        return [f"{name}: `# spec:` names a file the spec has not: {files}"], set()
    by_fn, every = spec or spec_literals(files)
    for n, fn, t, comment in lits:
        if re.match(r"lit: \S", comment):
            continue
        if not files:
            problems.append(f"{name}:{n}: {t}, and the file has no `# spec:` or `# own:` line")
            continue
        port = ported_fn(fn, by_fn)
        if value(t) in (by_fn[port] if port else every):
            continue
        where = f"fn {port}" if port else ", ".join(files)
        near = [x for x in every if M.from_bits(x) and abs(M.from_decimal(t) / M.from_bits(x)) in (10.0, 0.1, 100.0, 0.01)]
        hint = f" ({M.from_bits(near[0])!r} is: a power of ten off)" if near else ""
        problems.append(f"{name}:{n}: {t} is no literal of the spec's {where}{hint}")
    return problems, used


def generated_bits(root):
    """{spec file: the literal bits that gen.py's files have of it}: the constants of its section, and its tables, whose numbers are bit patterns."""
    out = {}
    for part in re.split(r"(?m)^# ── ", (root / "src/constants.cyr").read_text(encoding="utf-8"))[1:]:
        out.setdefault(part.split(" ", 1)[0], set()).update(value(t) for _, _, t, _ in cyr_literals(part))
    for f in R.FILES:
        path = f"src/{gen.module_stem(f).lower()}_tables.cyr"
        if path in gen.COMMITTED:
            out.setdefault(f, set()).update(int(x, 16) & (1 << 63) - 1 for x in re.findall(r"\b0x([0-9A-F]{16})\b", (root / path).read_text(encoding="utf-8")))
    return out


def missing(spec, used, dropped, rows):
    """The problems of what the port has not of `spec`, {file: {fn: its literals}}: `used` is {file: the bits it has}, and `rows` the register's."""
    problems = []
    for key in sorted({(f, fn) for f in spec for fn in spec[f]} | set(dropped)):
        gone = sorted(t for t in spec.get(key[0], {}).get(key[1], []) if value(t) not in used.get(key[0], set()))
        texts, why = dropped.get(key, ([], None))
        for t in sorted(set(gone) | set(texts)):
            if gone.count(t) > texts.count(t):
                problems.append(f"{key[0]}: fn {key[1]}'s literal {t} appears in no ported file, and DROPPED has no reason")
            elif gone.count(t) < texts.count(t):
                problems.append(f"{key[0]}: fn {key[1]}'s literal {t} is in DROPPED, and the port has it or the spec has not")
        if re.fullmatch(r"A\d+", why or "") and why not in rows:
            problems.append(f"{key[0]}: fn {key[1]}: ADR 002 has no row {why}")
    return problems


def self_test():
    spec = ({"light_time": {value("6.67430e-11"), value("0.5")}, "mean_anomaly": {value("1.2e-3")}, "lunar_longitude": {value("0.5")}},
            {value("6.67430e-11"), value("0.5"), value("1.2e-3"), value("7.25")})
    head = "# spec: sun.rs\n"
    cases = [  # (text, problems wanted)
        (head + "fn jyotish_light_time(x: f64): f64 {\n    return 0.0000000000667430 * x;\n}\n", 0),
        (head + "fn jyotish_light_time(x: f64): f64 {\n    return 0.000000000667430 * x;\n}\n", 1),     # a zero dropped
        (head + "fn jyotish_light_time(x: f64): f64 {\n    return 0.0000000000667431 * x;\n}\n", 1),    # a digit changed
        (head + "fn jyotish_light_time(x: f64): f64 {\n    return 0.0012 * x;\n}\n", 1),                # another fn's literal
        (head + "fn jyotish_mean_anomaly(x: f64): f64 {\n    return 0.0012 * x;\n}\n", 0),
        (head + "fn jyotish_moon_longitude(x: f64): f64 {\n    return 0.5 * x;\n}\n", 0),                 # named by the surface gate
        (head + "fn jyotish_moon_longitude(x: f64): f64 {\n    return 7.25 * x;\n}\n", 1),                # so a const of the file is not enough
        (head + "fn _jyotish_other(x: f64): f64 {\n    return 7.25 * x;\n}\n", 0),                    # a const of the file
        (head + "fn jyotish_mean_anomaly(x: f64): f64 {\n    return 3.5 * x;   # lit: the port's own\n}\n", 0),
        (head + "fn jyotish_mean_anomaly(x: f64): f64 {\n    return 3.5 * x;   # lit:\n}\n", 1),            # no reason given
        (head + 'fn jyotish_mean_anomaly(): i64 {\n    return f("9.75");   # 9.75\n}\n', 0),                # strings and comments
        ("fn jyotish_mean_anomaly(x: f64): f64 {\n    return 0.0012 * x;\n}\n", 1),                         # neither header
        ("# own: a kernel\nfn k(x: f64): f64 {\n    return 2.001953125 * x;\n}\n", 0),
        ("# own: a kernel\nfn k(x: f64): f64 {\n    return 2.002 * x;\n}\n", 1),                     # rounded
        ("# own:\nfn k(x: f64): f64 {\n    return 0.5 * x;\n}\n", 1)]                                # no reason given
    for k, (text, want) in enumerate(cases):
        got, _ = check_module("case", text, spec)
        if len(got) != want:
            raise SystemExit(f"literals --self-test: case {k} gave {got}, wanted {want} problems")
    facts, some = {"a.rs": {"f": ["0.5", "0.5", "7.25"], "g": ["3.5"]}}, {"a.rs": {value("3.5"), value("7.25")}}
    more = [({("a.rs", "f"): (["0.5", "0.5"], "A1")}, 0), ({}, 1), ({("a.rs", "f"): (["0.5"], "A1")}, 1), ({("a.rs", "f"): (["0.5", "0.5"], "A9")}, 1),
            ({("a.rs", "f"): (["0.5", "0.5"], "elsewhere")}, 0), ({("a.rs", "f"): (["0.5", "0.5", "7.25"], "A1")}, 1),
            ({("a.rs", "f"): (["0.5", "0.5"], "A1"), ("b.rs", "h"): (["1.0"], "A1")}, 1)]
    for k, (dropped, want) in enumerate(more):
        got = missing(facts, some, dropped, {"A1"})
        if len(got) != want:
            raise SystemExit(f"literals --self-test: dropped case {k} gave {got}, wanted {want} problems")
    print(f"literals --self-test: {len(cases) + len(more)} cases pass")
    return 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if len(argv) != 3 or argv[1] not in ("--check", "--complete"):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    root = Path(argv[2])
    problems, used, count, hand = [], {}, 0, 0
    for path in sorted((root / "src").rglob("*.cyr")):
        rel, text = str(path.relative_to(root)), path.read_text(encoding="utf-8")
        lits = cyr_literals(text)
        count += len(lits)
        if rel in gen.COMMITTED or not lits:
            continue
        hand += 1
        found, bits = check_module(rel, text)
        problems += found
        m = re.search(r"^# spec: (.+)$", text, re.M)
        for f in (x.strip() for x in m.group(1).split(",")) if m else ():
            used.setdefault(f, set()).update(bits)
    if argv[1] == "--complete":
        for f, bits in generated_bits(root).items():
            used.setdefault(f, set()).update(bits)
        rows = set(re.findall(r"(?m)^\| (A\d+) \|", REGISTER.read_text(encoding="utf-8")))
        problems += missing({f: R.float_literals(f) for f in R.FILES}, used, DROPPED, rows)
    for p in problems:
        print("  " + p)
    print(f"literals {argv[1]}: {count} float literals in src/ ({hand} hand-written files with any), {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
