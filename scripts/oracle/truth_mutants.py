"""Does the truth gate see a wrong coefficient? Each float literal of the model, one at a time, is made wrong by a part in a million, and then by one in a thousand.

    python3 -I -B scripts/oracle/truth_mutants.py . [--only house,sun]             # a quarter of an hour on 12 cores; records what it ran on
    python3 -I -B scripts/oracle/truth_mutants.py --check                          # the gate: the record is of the files as they are

A mutant is caught when some row of the cases goes past K, or a state or an event's presence comes out different. The smallest terms and the searches, whose
tolerance hides a part in a million, are caught at a part in a thousand. One that neither shows is printed: a guard, a
tolerance or a starting value changes nothing by that much and has to survive; a coefficient that survives is a hole in the cases. EXPECTED names the functions
where a survivor is of the first kind, with the reason; anywhere else it fails the run. The numbers a model takes from its published source are not literals
here: constants.py and theories.py hold and test those. The exact values do not depend on the model, so each row's are computed once, and a mutant costs the
model's calls alone. The precision check is here too: the truths at 384 bits are those at 256. (falak 2.0.1's, rewritten for modules that import each other.)
"""
import argparse
import ast
import hashlib
import importlib
import importlib.util
import multiprocessing
import os
import random
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import truth_check as TC  # noqa: E402
from truth import real as T  # noqa: E402

RECORD = HERE / "mutants.txt"
MODULES = ("aberration", "apparent", "aspect", "calendar", "coords", "delta_t", "eclipse", "elp2000", "event", "frames", "house", "moon", "nutation", "orbital",
           "parallax", "phase", "phenomena", "physical", "planetary", "refraction", "riseset", "spk", "star", "summing", "sun", "top2013", "transit", "vsop87", "zodiac")
# model/falak.py is not here: it is falak 2.1.1's, written again, and the bridge's golden rows replay it through falak's own code, bit for bit (ADR 008).
# Which cases run a module, by the start of their names, beside its own.
USED_BY = {"spk": ("jpl.",), "summing": ("phase.next", "event.next", "transit.next_ingress(Sun)", "phenomena.next_conjunction(Venus)"), "apparent": ("transit.daily", "event.next"),
           "transit": ("phenomena.next_station(Mercury)",), "top2013": ("planetary.compute_position(Saturn)",), "planetary": ("apparent.apparent(Mars)",),
           "aberration": ("apparent.apparent(Mars)",), "phenomena": (), "coords": ("sun.solar_position",)}
GUARD = "a guard, a range or a class boundary"
START = "a solver's start, tolerance, step or derivative: it changes the way, not the answer"
SMALL = "too small beside what half an ulp of a date moves; model_check.py holds it to the spec, and constants.py the spec to its source"
UNDER = "a thousandth of it moves a rising by less than the 2 ms the search allows"
EDGE = "half a sign, which tells where a search goes by; truth/first.py holds that it passes nothing over"
CONTROL = "the control: nothing is changed, so nothing may be caught"
EXPECTED = {
    ("aberration", "annual_aberration", "1e-10"): GUARD, ("calendar", "jd_to_unix", "1e-3"): GUARD, ("calendar", "validate_time_parts"): GUARD,
    ("coords", "normalize_degrees"): GUARD, ("coords", "normalize_radians"): GUARD,
    **{("delta_t", "historic_delta_t", y): GUARD for y in ("500.0", "1600.0", "1700.0", "1800.0")},
    **{("frames", f, "1.0"): "a length that cancels" for f in ("fk5_to_icrs", "icrs_to_fk5")},
    ("house", "placidus_houses", "90.0"): GUARD, **{("house", "placidus_cusp", x): START for x in ("2.0", "1e-9")},
    **{("apparent", "module", x): START for x in ("1e-9",)},
    **{("apparent", "module", x): SMALL for x in ("13.176358",)},
    **{("eclipse", "syzygy", x): GUARD for x in ("0.36",)},
    **{("eclipse", "syzygy", x): SMALL for x in ("0.00000215", "0.009173")}, ("eclipse", "mean_jde", "0.00000000073"): SMALL,
    **{("eclipse", "classify_solar", x): GUARD for x in ("1.5433", "0.9972", "0.0047", "0.00464", "1.0")},
    **{("eclipse", "classify_lunar", x): GUARD for x in ("1.0",)},
    **{("eclipse", "eclipses_in_year", x): GUARD for x in ("20.0",)},
    **{("event", "module", x): START for x in ("13.176358", "4.092339", "1.602131", "0.985609", "0.524033", "0.083091", "0.033460", "0.011733", "0.005981", "0.003972")},
    **{("event", "next_season", x): GUARD for x in ("360.0",)},
    **{("event", "next_season", x): START for x in ("20.0", "1e-8", "300.0")},
    **{("event", "synodic_search_span", x): START for x in ("0.5", "40.0", "1.3", "800.0", "20000.0", "10.0", "5.0")},
    **{("event", "synodic_search_span", x): GUARD for x in ("360.0",)},
    **{("event", "find_synodic_event", x): GUARD for x in ("90.0",)},
    **{("event", "find_synodic_event", x): START for x in ("1e-8", "10.0")},
    **{("phase", "current_phase", x): GUARD for x in ("315.0",)},
    **{("phase", "next_phase", x): START for x in ("4.0", "2.0", "1e-8", "5.0")},
    **{("phase", "next_phase", x): GUARD for x in ("90.0", "180.0", "360.0")},
    **{("phase", "lunation_number", x): GUARD for x in ("360.0",)},
    **{("phenomena", "module", x): START for x in ("1e-6",)},
    **{("phenomena", "elongation_from_sun", x): GUARD for x in ("180.0",)},
    **{("phenomena", "elongation_rate", x): START for x in ("0.125", "2.0", "1.0", "8.0", "12.0")},
    **{("phenomena", "next_greatest_elongation", x): START for x in ("1.0",)},
    **{("phenomena", "next_station", x): START for x in ("5.0",)},
    **{("phenomena", "next_opposition", x): START for x in ("5.0",)},
    **{("phenomena", "next_opposition", x): GUARD for x in ("90.0",)},
    **{("phenomena", "next_conjunction", x): START for x in ("5.0",)},
    **{("phenomena", "next_conjunction", x): GUARD for x in ("90.0",)},
    **{("planetary", "solve_kepler", x): START for x in ("1.0",)},
    **{("planetary", "solve_kepler", x): GUARD for x in ("1e-15", "1e-12")},
    **{("riseset", "module", x): START for x in ("1e-8", "0.0009765625")},
    **{("riseset", "equatorial_place", x): UNDER for x in ("3600.0",)},
    **{("riseset", "normalize_m", x): START for x in ("1.0",)},
    **{("riseset", "interpolate", x): UNDER for x in ("3.0", "4.0")},
    **{("riseset", "Day.hour_angle_dec", x): GUARD for x in ("180.0",)},
    **{("riseset", "Day.excess", x): START for x in ("1.0",)},
    **{("riseset", "Day.transit", x): START for x in ("1.0",)},
    **{("riseset", "Day.transit", x): GUARD for x in ("360.0",)},
    **{("riseset", "Day.crossing", x): GUARD for x in ("360.0", "1e-12")},
    **{("riseset", "Day.crossing", x): START for x in ("1.0", "1e-6", "0.5")},
    **{("riseset", "rise_set_transit", x): GUARD for x in ("90.0", "360.0")},
    **{("riseset", "rise_set_transit", x): START for x in ("1.0",)},
    **{("spk", "SpkFile.apparent_position", x): START for x in ("1e-7",)},
    **{("summing", "find_root", x): START for x in ("0.5",)}, ("summing", "search_start", "2.0"): START, ("summing", "search_start", "0.0078125"): GUARD,
    ("summing", "comes_back", "2.0"): GUARD, ("transit", "turning_point", "1e-6"): START, ("transit", "next_ingress", "15.0"): EDGE,
    ("top2013", "elliptic_elements", "1.0"): GUARD, ("aspect", "angular_separation", "180.0"): GUARD, ("parallax", "correct_lunar_position", "3600.0"): SMALL,
    **{("top2013", "ellxyz", x): START for x in ("0.125", "0.5", "2.0", "0.375", "3.0", "1.0")},
    **{("top2013", "ellxyz", x): GUARD for x in ("1e-15",)},
    **{("transit", "module", x): START for x in ("0.007", "0.003", "0.002", "0.25", "5.0", "1.0", "40.0", "800.0", "2.0", "1200.0", "3.0", "3000.0", "4500.0", "6500.0", "12500.0", "0.125")},
    **{("transit", "half_turn", x): GUARD for x in ("180.0", "360.0")},
    **{("transit", "daily_motion", x): START for x in ("0.1",)},
    **{("transit", "rate", x): START for x in ("2.0", "8.0", "12.0")},
    **{("transit", "motion_state", x): GUARD for x in ("5.0",)},
    **{("transit", "next_ingress", x): START for x in ("1e-8",)},
    **{("transit", "next_retrograde_station", x): START for x in ("5.0", "1e-6")},
    ("refraction", "refraction_with_conditions", "273.0"): GUARD, ("star", "position_at", "1e-12"): GUARD, ("star", "position_at", "90.0"): GUARD}


def literals(module):
    """[(line, column, end column, text, the function it is in)] of the float literals that are not zero; a module's own constants are "module"."""
    src = (HERE / "model" / f"{module}.py").read_text(encoding="utf-8")
    lines, out = src.encode().split(b"\n"), []

    def walk(node, owner):
        for n in ast.iter_child_nodes(node):
            name = f"{owner}.{n.name}".lstrip(".") if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else owner
            if isinstance(n, ast.Constant) and type(n.value) is float and n.value != 0.0:
                out.append((n.lineno, n.col_offset, n.end_col_offset, lines[n.lineno - 1][n.col_offset:n.end_col_offset].decode(), owner or "module"))
            walk(n, name)
    walk(ast.parse(src), "")
    return out


def rows_of(job):
    """[(arguments, exact values, spread)] of one case, and the seconds they took."""
    name, rows = job
    case, rng, out = TC.CASES[name], random.Random(zlib.crc32(name.encode()) + 7), []
    samples = [*case.edges, *(tuple(case.sample(rng)) for _ in range(max(5, rows // max(1, case.cost // 5))))]
    with T.wide_range():
        for args in samples:
            got = TC.outputs(case, args, case.model)
            if isinstance(got, str):
                continue
            try:
                exact, spread = TC.measure(case, args, *got)
            except ArithmeticError:
                continue
            out.append((args, [pack(v) for v in exact], [pack(s) for s in spread]))
    return name, out


def pack(v):
    """A Real as doubles that add up to it, so that it can go between processes."""
    return ("R", T.key(v)) if isinstance(v, T.Real) else ("L", [pack(x) for x in v]) if isinstance(v, list) else ("P", v)


def unpack(p):
    kind, v = p
    return sum(v[1:], T.Real(v[0])) if kind == "R" else [unpack(x) for x in v] if kind == "L" else v


ROWS = {}


class Patched:
    """An import of one model module from changed text."""

    def __init__(self, module, source):
        self.name, self.source = f"model.{module}", source

    def find_spec(self, name, path=None, target=None):
        return importlib.util.spec_from_loader(name, self) if name == self.name else None

    def create_module(self, spec):
        return None

    def exec_module(self, mod):
        exec(compile(self.source, self.name, "exec"), mod.__dict__)


def mutant(job):
    """(job, the largest figure seen, the case, the step it was seen at): the model is imported afresh with the one literal changed."""
    for step in (1.0,) if job[1][4] == CONTROL else (1.000001, 1.001):
        worst = changed(job, step)
        if worst[0] > TC.K:
            break
    return job, *worst, step


def changed(job, step):
    module, (line, a, b, text, _) = job
    lines = (HERE / "model" / f"{module}.py").read_text(encoding="utf-8").encode().split(b"\n")
    lines[line - 1] = lines[line - 1][:a] + f"({text} * {step})".encode() + lines[line - 1][b:]
    finder = Patched(module, b"\n".join(lines))
    for m in [m for m in sys.modules if m.split(".")[0] in ("model", "truth") and m != "truth.real"]:
        del sys.modules[m]
    sys.meta_path.insert(0, finder)
    worst = (0.0, "")
    try:
        cases = {c.name: c for c in importlib.import_module("truth.cases").CASES}
        error = importlib.import_module("model.num").JyotishError
        starts = (module + ".", *USED_BY.get(module, ()))
        for name in sorted((n for n in cases if n.startswith(starts)), key=lambda n: cases[n].cost):
            for args, exact, spread in ROWS[name]:
                case = cases[name]
                try:
                    got = TC.as_list(case.model(*args))
                except (error, ArithmeticError, ValueError):
                    return float("inf"), name
                kinds = case.kinds[1:] * len(got) if case.kinds[0] == "*" else case.kinds
                with T.wide_range():
                    if len(TC.group(kinds, got)) != len(exact):
                        return float("inf"), name
                    f = TC.compare(case, got, kinds, [unpack(x) for x in exact], [unpack(x) for x in spread])
                if isinstance(f, str) or not f[0] <= TC.K:
                    return float("inf"), name
                if f[0] > worst[0]:
                    worst = (f[0], name)
        return worst
    finally:
        sys.meta_path.remove(finder)


def precision(job):
    """The largest difference of one case's truths at 256 and at 384 bits, relative to the value."""
    name, rows = job
    case, rng, worst = TC.CASES[name], random.Random(384), 0.0
    from truth import sky
    for _ in range(max(2, rows // case.cost)):
        args = tuple(case.sample(rng))
        got = TC.outputs(case, args, case.model)
        if isinstance(got, str):
            continue
        ctx = [case.prepare(*args)] if case.prepare else []
        with T.wide_range():
            low = flat(TC.as_list(case.truth(*args, *ctx)))
            sky._sums.clear()
            with T.at(384):
                high = flat(TC.as_list(case.truth(*args, *ctx)))
                for x, y in zip(low, high):
                    if isinstance(y, T.Real) and not y.is_nan() and abs(y) > 1e-40:
                        worst = max(worst, float(abs(x - y) / abs(y)))
            sky._sums.clear()
    return name, worst


def flat(xs):
    return [y for x in xs for y in (flat(x) if isinstance(x, (list, tuple)) else [x])]


def inputs():
    """One sha256 over every file the result depends on."""
    files = [*sorted((HERE / "model").glob("*.py")), *sorted((HERE / "truth").glob("*.py")),
             *(HERE / n for n in ("truth_check.py", "truth_mutants.py", "constants.py", "theories.py", "published.txt", "../../lib/falak.cyr"))]
    return hashlib.sha256("".join(f"{f.relative_to(HERE)} {hashlib.sha256(f.read_bytes()).hexdigest()}\n" for f in files).encode()).hexdigest()


def check_record():
    """The gate: the recorded run passed, and it was of these very files."""
    digest, _, said = RECORD.read_text(encoding="utf-8").strip().partition(" ") if RECORD.exists() else ("", "", "no record")
    same = digest == inputs()
    print(f"truth_mutants --check: the record is {'of these files' if same else 'NOT of these files; run truth_mutants.py . again'}: {said}")
    return 0 if same else 1


def main(argv):
    if argv[1:2] == ["--check"]:
        return check_record()
    p = argparse.ArgumentParser(prog="truth_mutants.py")
    p.add_argument("root")
    p.add_argument("--only", default="")
    p.add_argument("--rows", type=int, default=24)
    p.add_argument("--workers", type=int, default=max(2, (os.cpu_count() or 4) - 4))
    a = p.parse_args(argv[1:])
    before = inputs()                                            # what this run is of, should a file change under it
    modules = [m for m in MODULES if not a.only or m in a.only.split(",")]
    starts = tuple(s for m in modules for s in (m + ".", *USED_BY.get(m, ())))
    names = sorted((n for n in TC.CASES if n.startswith(starts)), key=lambda n: -TC.CASES[n].cost)
    fork = multiprocessing.get_context("fork")
    with ProcessPoolExecutor(a.workers, mp_context=fork) as pool:
        ROWS.update(pool.map(rows_of, [(n, a.rows) for n in names]))
        got = list(pool.map(precision, [(n, 12) for n in names])) if not a.only else [("not asked", 0.0)]
    name, worst = max(got, key=lambda r: r[1])
    if not a.only:
        print(f"truth_mutants: {len(got)} cases' truths at 384 bits differ from 256 bits by at most {worst:.1e} of the value ({name})", flush=True)
    jobs = [(m, x) for m in modules for x in literals(m)]
    controls = [(m, (*literals(m)[0][:4], CONTROL)) for m in modules if literals(m)]
    caught, coarse, left, used = 0, 0, [], set()
    with ProcessPoolExecutor(a.workers, mp_context=fork) as pool:         # forked now, so that each worker has ROWS
        for (module, (line, _, _, text, owner)), figure, case, step in pool.map(mutant, [*controls, *jobs]):
            if owner == CONTROL:
                if figure > TC.K:
                    left.append(f"the unchanged model/{module}.py is caught, by {case}: the harness is wrong")
                continue
            if figure > TC.K:
                caught, coarse = caught + 1, coarse + (step == 1.001)
                continue
            why = EXPECTED.get((module, owner)) or EXPECTED.get((module, owner, text))
            used |= {(module, owner), (module, owner, text)} & EXPECTED.keys()
            if not why:
                left.append(f"not caught: model/{module}.py:{line} {owner}: {text} (figure {figure:.2g})")
    left += [f"expected to survive, and caught: {k}" for k in sorted(EXPECTED.keys() - used) if k[0] in modules]
    for x in left:
        print("  " + x)
    said = f"{len(jobs)} literals made wrong: {caught} caught, {coarse} of them at 1e-3 and the rest at 1e-6; {len(jobs) - caught} not, {len(left)} unexplained"
    print(f"truth_mutants: {said}")
    bad = bool(left) or worst > 1e-30
    if not a.only and not bad:
        RECORD.write_text(f"{before} {said}\n", encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
