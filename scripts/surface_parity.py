"""Surface parity (port plan §6, step 5): every public item of jyotish 1.1.0 has its Cyrius name, or an ADR 002 row.

    python3 -I -B scripts/surface_parity.py .             # the gate: every landed module's items
    python3 -I -B scripts/surface_parity.py . --complete  # M8: a module that has not landed fails too
    python3 -I -B scripts/surface_parity.py --list        # every item and the name it gets
    python3 -I -B scripts/surface_parity.py --self-test

The spec is read from its recorded facts. D6's names:

- `pub fn f`                              -> `fn jyotish_f(`; a module whose name carries meaning keeps it (PREFIX): `fn jyotish_vsop87_f(`,
                                             and in moon, elp2000 and sun it stands for `lunar_` or `solar_`: `fn jyotish_moon_longitude(`
- `impl T { pub fn m }`                   -> `fn jyotish_<t>_m(`
- `pub struct T` / `pub enum T`           -> `struct JyotishT` / `enum JyotishT`, its variants `JYOTISH_<T>_<VARIANT>`
- `JyotishError`                          -> `JYOTISH_ERR_<VARIANT>` codes and `struct JyotishError` (D10)
- `Display`                               -> `fn jyotish_<t>_display(`
- `derive(PartialEq)` of a struct         -> `fn jyotish_<t>_eq(`; an enum's members are integers, which `==` compares (ADR 002 row 8)
- `Serialize` / `Deserialize`             -> `fn jyotish_<t>_to_json(` / `fn jyotish_<t>_from_json(` (D11)
- a type that owns a Vec or a String      -> `fn jyotish_<t>_init(`, `_drop(` and, where 1.1.0 derives Clone, `_clone(` (ADR 002 row 7).
                                             `Star` is one: its two names are copied when it is read from JSON (row 18)
- `pub const X`, and the star catalogue   -> `JYOTISH_X`, a type's as `JYOTISH_<T>_X` and the kernel reader's as `JYOTISH_NAIF_X`
- an `#[instrument]` span                 -> `_jyotish_span(SK_DEBUG, "jyotish::event::f");` (D8), and on the next line the `defer` that closes it
- a tracing event                         -> the same level, target and message: `SK_ERROR, "jyotish::house", "…"`

RENAMED gives the names these rules do not, and NOT_CARRIED the items an ADR 002 row drops; an entry that matches nothing, or a row the
register has not, is an error. Milestones and landed modules are scripts/oracle/milestones.py's. (falak 2.0.1's script, for jyotish's surface.)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "oracle"))

import milestones as MS  # noqa: E402
import rustsrc as R  # noqa: E402

REGISTER = HERE.parent / "docs" / "adr" / "002-port-api-divergences.md"
# module: (its functions' prefix, what the prefix stands for in their names)
PREFIX = {"moon.rs": ("jyotish_moon_", "lunar_"), "elp2000/mod.rs": ("jyotish_elp2000_", "lunar_"), "sun.rs": ("jyotish_sun_", "solar_"),
          "vsop87/mod.rs": ("jyotish_vsop87_", ""), "top2013/mod.rs": ("jyotish_top2013_", ""), "event.rs": ("jyotish_event_", ""),
          "phenomena.rs": ("jyotish_phenomena_", ""), "physical.rs": ("jyotish_physical_", "")}
CONSTS = {"jpl/mod.rs": "JYOTISH_NAIF_"}
RENAMED = {"fn logging.rs::try_init": "fn jyotish_log_init(", "type frames.rs::Matrix3": "struct JyotishMatrix3 "}
NOT_CARRIED = {"type error.rs::Result": 2, "impl Default for KahanSum": 1}                                # ADR 002's row
HELD = 12                                                                                                 # the row of orbital.rs (D9)
OWNED = re.compile(r"\b(Vec|String)\b")


def snake(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def target(f):
    """tracing's target of a spec file: its module path."""
    return "jyotish::" + f.removesuffix(".rs").removesuffix("/mod").replace("/", "::")


def free(f, name):
    """The Cyrius name of a module's public function."""
    prefix, stands_for = PREFIX.get(f, ("jyotish_", ""))
    return prefix + name.removeprefix(stands_for)


def items():
    """[(what, spec file, the Cyrius text wanted, or the ADR 002 row that drops it)] of the whole public surface."""
    out = []
    for f in R.FILES:
        types, enums = {}, set()
        for name, vis, derives, _, fields in R.structs(f):
            if vis != "pub":
                continue
            types[name] = derives
            out.append((f"struct {name}", f, f"struct Jyotish{name} "))
            if any(OWNED.search(m[2]) or "Deserialize" in derives and m[2].startswith("&'static") for m in fields):
                out += [(f"{name} owns memory: {op}", f, f"fn jyotish_{snake(name)}_{op}(")
                        for op in ("init", "drop", *(["clone"] if "Clone" in derives else []))]
        for name, vis, derives, _, variants in R.enums(f):
            if vis != "pub":
                continue
            if name == "JyotishError":
                out.append((f"enum {name}", f, "struct JyotishError "))
                out += [(f"{name}::{v}", f, f"JYOTISH_ERR_{snake(v.removesuffix('Error')).upper()} ") for v, *_ in variants]
                out.append((f"impl fmt::Display for {name}", f, "fn jyotish_error_display("))
                continue
            types[name] = derives
            enums.add(name)
            out.append((f"enum {name}", f, f"enum Jyotish{name} "))
            out += [(f"{name}::{v}", f, f"JYOTISH_{snake(name).upper()}_{snake(v).upper()} ") for v, *_ in variants]
        for name, derives in types.items():
            for d, suffix in (("PartialEq", "eq"), ("Serialize", "to_json"), ("Deserialize", "from_json")):
                if d in (x.rpartition("::")[2] for x in derives) and not (d == "PartialEq" and name in enums):
                    out.append((f"derive {d} for {name}", f, f"fn jyotish_{snake(name)}_{suffix}("))
        for owner, trait, name, vis, *_ in R.fns(f):
            if trait and owner in types:
                want = f"fn jyotish_{snake(owner)}_display(" if trait == "fmt::Display" else "no rule"
                out.append((f"impl {trait} for {owner}", f, want))
            elif vis == "pub" and owner in types:
                out.append((f"{owner}::{name}", f, f"fn jyotish_{snake(owner)}_{name}("))
            elif vis == "pub":
                out.append((f"fn {f}::{name}", f, "no rule" if owner else f"fn {free(f, name)}("))
        out += [(f"type {f}::{a[0]}", f, "no rule") for a in R.aliases(f) if a[1] == "pub"]
        out += [(f"const {f}::{c[0]}{'::' if c[0] else ''}{c[1]}", f, f"{CONSTS.get(f, 'JYOTISH_')}{snake(c[0]).upper()}{'_' if c[0] else ''}{c[1]} ")
                for c in R.consts(f) if c[2] == "pub"]
        out += [(f"span {f}::{fn}", f, f'_jyotish_span(SK_{level.upper()}, "{target(f)}::{fn.rpartition("::")[2]}");') for fn, level, _ in R.spans(f)]
        out += [(f"event {f}::{fn}: {msg}", f, f'SK_{level.upper()}, "{target(f)}", "{msg}"') for fn, level, msg, _ in R.events(f)]
    return [(what, f, HELD if MS.FILES[f] == "held" else NOT_CARRIED.get(what) or RENAMED.get(what, want)) for what, f, want in out]


def ported_names():
    """{Cyrius function: Rust function} of the public functions whose Cyrius name does not end with the Rust one; literals.py reads this."""
    out = {}
    for what, f, want in items():
        m = re.match(r"fn \S+::(\w+)$", what)
        if m and isinstance(want, str) and not want[3:-1].endswith("_" + m[1]):
            out[want[3:-1]] = m[1]
    return out


def check(src, landed, complete=False, register=None):
    """(problems, {milestone: [carried, all]}) against the Cyrius text `src`, for the landed modules."""
    problems, tally, taken = [], {}, {}
    every = items()
    code = re.sub(r"(?m)^\s*#.*$", "", src)                  # an example in a comment is no span
    flat = re.sub(r"\s+", " ", code)

    def has(what, want):
        if not what.startswith(("event ", "span ")):
            return re.search(r"(?m)^\s*(?:public |pub )?(?:const |var )?" + re.escape(want.rstrip(" (")) + r"(?=[\s(<{=;:\[])", code)
        taken[want] = taken.get(want, 0) + 1                # two spans of one module can have one name: each needs its own
        return flat.count(want) >= taken[want]
    for what, f, want in every:
        ms = MS.FILES[f]
        t = tally.setdefault(ms, [0, 0])
        t[1] += 1
        if isinstance(want, int):                           # an ADR 002 row
            t[0] += 1
        elif want == "no rule":
            problems.append(f"UNKNOWN: {what}: no naming rule covers it")
        elif has(what, want):
            t[0] += 1
        elif landed(f):
            problems.append(f"MISSING: {what}: no `{want.strip()}` in src/")
        elif complete:
            problems.append(f"NOT LANDED ({ms}): {what}")
    # sakshi holds 16 open spans, so one that is never closed takes a place for good
    for m in re.finditer(r'_jyotish_span\((SK_\w+), "([^"]*)"\);(.*\n\s*)(.*)', code):
        if m[4].strip() != f"defer {{ sakshi_span_exit_at({m[1]}); }}":
            problems.append(f"NOT CLOSED: the span {m[2]} has no `defer {{ sakshi_span_exit_at({m[1]}); }}` on the next line")
    whats = {w for w, *_ in every}
    problems += [f"STALE: {k} names no item of the spec" for k in (*RENAMED, *NOT_CARRIED) if k not in whats]
    api = (register if register is not None else REGISTER.read_text(encoding="utf-8")).partition("### The API")[2].partition("\n### ")[0]
    rows = {int(n) for n in re.findall(r"(?m)^\| (\d+) \|", api)}
    problems += [f"NO ROW: ADR 002 has no API row {n}, which drops an item" for n in sorted({w for *_, w in every if isinstance(w, int)} - rows)]
    names = [w for what, _, w in every if isinstance(w, str) and not what.startswith(("event ", "span "))]
    problems += [f"CLASH: two items want `{n.strip()}`" for n in sorted({n for n in names if names.count(n) > 1})]
    return problems, tally


def self_test():
    """The gate on made-up libraries: all of it, one name short, and nothing landed."""
    real = items()
    full = "\n".join(f"{w}\n    defer {{ sakshi_span_exit_at({w[14:w.index(',')]}); }}" if w.startswith("_jyotish_span(") else f"{w})" if w.endswith("(") else f"{w} x"
                     for *_, w in real if isinstance(w, str))
    got = check(full, lambda f: True, complete=True)[0]
    assert got == [], got[:5]
    cases = 1
    for drop in ("fn jyotish_moon_longitude(", "fn jyotish_elp2000_longitude(", "fn jyotish_sun_equation_of_time(", "JYOTISH_PLANET_MARS ", "fn jyotish_star_from_json(",
                 "fn jyotish_spk_segment_clone(", "JYOTISH_J2000_0 ", "JYOTISH_NAIF_EARTH ", "JYOTISH_ASPECT_KIND_ALL ", "JYOTISH_NAVIGATIONAL_STARS ", "JYOTISH_ERR_MATH ",
                 "fn jyotish_log_init(", "struct JyotishMatrix3 ", "fn jyotish_eclipse_eq(", "fn jyotish_sign_display(", "fn jyotish_spk_file_apparent_position(",
                 '_jyotish_span(SK_DEBUG, "jyotish::phenomena::next_station");', 'SK_DEBUG, "jyotish::jpl", "opened SPK kernel"'):
        assert drop in full, drop
        line = next(ln for ln in full.split("\n") if ln.startswith(drop))
        got = check(full.replace(line + "\n", "", 1), lambda f: True)[0]
        assert len(got) == 1 and got[0].startswith("MISSING"), (drop, got)
        cases += 1
    one = '_jyotish_span(SK_DEBUG, "jyotish::eclipse::next_solar_eclipse");\n    '
    for wrong in (one + "return 0;", one + "defer { sakshi_span_exit_at(SK_TRACE); }", one + "# defer { sakshi_span_exit_at(SK_DEBUG); }"):
        got = check(wrong + "\n", lambda f: False)[0]
        assert len(got) == 1 and got[0].startswith("NOT CLOSED"), (wrong, got)
        cases += 1
    quoted = "# " + one.strip() + "\n# fn jyotish_next_solar_eclipse() {}"                              # what a comment holds is none
    assert check(quoted, lambda f: False)[1] == check("", lambda f: False)[1]
    assert check("", lambda f: False)[0] == []
    assert len(check("", lambda f: f == "zodiac.rs")[0]) == sum(f == "zodiac.rs" for _, f, _ in real)
    got = check(full, lambda f: True, register="### The API\n| 1 | a |\n| 2 | b |\n\n### Accuracy\n| 12 | c |\n")[0]
    assert len(got) == 1 and got[0].startswith("NO ROW"), got                                             # the held bridge's row is gone

    def count(test):
        return sum(bool(test(w)) for w, *_ in real)
    assert count(lambda w: re.match(r"(fn \S+|[A-Z]\w+)::[a-z]\w*$", w)) == 178 and count(lambda w: w.startswith("const ")) == 10
    assert (count(lambda w: w.startswith("struct ")), count(lambda w: w.startswith("enum "))) == (18, 13)
    assert (count(lambda w: w.startswith("span ")), count(lambda w: w.startswith("event "))) == (17, 5)
    assert count(lambda w: w.startswith("derive Serialize")) == count(lambda w: w.startswith("derive Deserialize")) == 16
    assert ported_names()["jyotish_moon_distance_km_meeus"] == "lunar_distance_km_meeus" and "jyotish_vsop87_planet_heliocentric" not in ported_names()
    print(f"surface_parity --self-test: ok ({cases + 10} cases)")
    return 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if argv[1:] == ["--list"]:
        for what, f, want in items():
            print(f"{MS.FILES[f]:4}  {what:60} {f'— ADR 002 row {want}' if isinstance(want, int) else want.strip(' (')}")
        return 0
    if not argv[1:] or argv[1].startswith("-") or argv[2:] not in ([], ["--complete"]):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    src = "\n".join(p.read_text(encoding="utf-8") for p in sorted((Path(argv[1]) / "src").rglob("*.cyr")))
    src = re.sub(r"(?m)^ +-?\d.*\n", "", src)       # the tables' rows, most of src/: numbers, which name nothing
    problems, tally = check(src, lambda f: f in MS.LANDED, complete=argv[2:] == ["--complete"])
    for p in problems:
        print("  " + p)
    parts = ", ".join(f"{m} {tally[m][0]}/{tally[m][1]}" for m in MS.ORDER if m in tally)
    print(f"surface parity: {sum(t[0] for t in tally.values())} of {sum(t[1] for t in tally.values())} items carried or with a row ({parts}); "
          f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
