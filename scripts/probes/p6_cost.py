"""P6 (port plan §6): what jyotish will cost in Cyrius: an estimate for each of 1.1.0's 49 benches, before any module exists.

    python3 -I -B scripts/probes/p6_cost.py            # count, time the operations, predict (run it alone on the host)
    python3 -I -B scripts/probes/p6_cost.py --counts   # the counts alone

The model counts what a bench's call makes, in the port's form of each function: every transcendental, and the two operations the long series are made of, a Kahan
addition and a complex product. Each is then timed in Cyrius on x86_64 ELF, with ganita's correctly rounded functions: the least of 7 processes on one pinned
core, each the least of 51 rounds that alternate the operations, less the loop's own floor. The prediction is counts × cost. Other arithmetic, calls and
branches come on top, so it is a floor. The run prints the host's load before and after, and says so when the host was not quiet. (falak 2.0.1's, adapted.)
"""
import array
import math
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))

import mpfr_ref as M  # noqa: E402
import theories as T  # noqa: E402
from model import (aberration, apparent, aspect, calendar, delta_t, eclipse, elp2000, event, frames, house, moon, num, nutation, phase, phenomena, planetary,  # noqa: E402
                   refraction, riseset, star, summing, sun, top2013, transit, vsop87, zodiac)

WORK = ROOT / "build" / "p6"
QUIET = 1.5                                 # the 1-minute load average above which the timings are an order and not figures
JD = 2451545.0
ANGLE, UNIT = (lambda r: r.uniform(-700.0, 700.0)), (lambda r: r.uniform(-1.0, 1.0))
# operation → (the Cyrius call on x and y, how its arguments are drawn); the last two are loops of their own in the driver
PRIMS = {
    "sin": ("ganita_f64_sin_cr(x)", ANGLE), "cos": ("ganita_f64_cos_cr(x)", ANGLE), "sin_cos": ("", ANGLE), "tan": ("ganita_f64_tan_cr(x)", lambda r: r.uniform(-1.6, 1.6)),
    "asin": ("ganita_f64_asin_cr(x)", UNIT), "acos": ("ganita_f64_acos_cr(x)", UNIT), "atan": ("ganita_f64_atan_cr(x)", lambda r: r.uniform(-5.0, 5.0)),
    "atan2": ("ganita_f64_atan2_cr(x, y)", UNIT), "hypot": ("ganita_f64_hypot_cr(x, y)", UNIT),
    "Kahan addition": ("", UNIT), "complex product": ("", UNIT)}


def mars_place(jd):
    return planetary.compute_position("Mars", jd)[1:4]


def benches():
    """[(criterion name, the call)] with benches/benchmarks.rs's inputs."""
    sirius = star.find_star("Sirius")
    nothing = lambda: None  # noqa: E731 — strings and integers alone: no operation counted here
    return [
        ("planet_display", nothing), ("planet_serialize", nothing), ("planet_deserialize", nothing), ("gregorian_to_jdn", lambda: calendar.gregorian_to_jdn(2024, 3, 25)),
        ("jdn_to_gregorian", lambda: calendar.jdn_to_gregorian(2460394)), ("gregorian_to_jd", lambda: calendar.gregorian_to_jd(2024, 3, 25, 14, 30, 0.0)),
        ("gmst_degrees", lambda: calendar.gmst_degrees(2460394.5)), ("unix_to_jd", lambda: calendar.unix_to_jd(1711324800)), ("delta_t", lambda: delta_t.delta_t(2024.5)),
        ("solar_longitude", lambda: sun.solar_longitude(JD)), ("solar_position", lambda: sun.solar_position(JD)), ("lunar_longitude", lambda: moon.lunar_longitude(JD)),
        ("lunar_position", lambda: moon.lunar_position(JD)), ("elp2000_coordinates", lambda: elp2000.lunar_coordinates(JD)),
        ("mars_position", lambda: planetary.compute_position("Mars", JD)), ("all_planet_positions", lambda: planetary.compute_all_positions(JD)),
        ("nutation_components", lambda: nutation.nutation_components(JD)), ("true_obliquity", lambda: nutation.true_obliquity(JD)),
        ("nutation_components_2006a", lambda: nutation.nutation_components_2006a(JD)), ("vsop87_earth", lambda: vsop87.earth_heliocentric(JD)),
        ("top2013_saturn", lambda: top2013.planet_heliocentric("Saturn", JD)), ("vsop87_jupiter", lambda: vsop87.planet_heliocentric("Jupiter", JD)),
        ("apparent_mars", lambda: apparent.apparent_position("Mars", JD)), ("apparent_sun", lambda: apparent.apparent_sun(JD)), ("apparent_moon", lambda: apparent.apparent_moon(JD)),
        ("apply_aberration", lambda: aberration.apply_aberration(45.0, 1.5, 280.0, 23.44, JD)),
        ("light_time_correction", lambda: aberration.light_time_correction(JD, mars_place, vsop87.earth_heliocentric)),
        ("placidus_houses", lambda: house.compute_houses("Placidus", JD, 51.5, -0.1)), ("whole_sign_houses", lambda: house.compute_houses("WholeSign", JD, 51.5, -0.1)),
        ("sun_rise_set", lambda: riseset.rise_set_transit("Sun", 2000, 1, 1, 51.5, -0.1)), ("next_vernal_equinox", lambda: event.next_season("VernalEquinox", JD)),
        ("lunar_phase_angle", lambda: phase.phase_angle(JD)), ("next_full_moon", lambda: phase.next_phase("FullMoon", JD)),
        ("next_solar_eclipse", lambda: eclipse.next_eclipse(JD, True)), ("next_lunar_eclipse", lambda: eclipse.next_eclipse(JD, False)),
        ("elongation_from_sun", lambda: phenomena.elongation_from_sun("Venus", JD)),
        ("next_greatest_elongation_mercury", lambda: phenomena.next_greatest_elongation("Mercury", JD)), ("next_opposition_mars", lambda: phenomena.next_opposition("Mars", JD)),
        ("refraction_bennett", lambda: refraction.refraction_bennett(10.0)), ("refraction_saemundsson", lambda: refraction.refraction_saemundsson(10.0)),
        ("refraction_with_conditions", lambda: refraction.refraction_with_conditions(10.0, 990.0, 5.0)), ("find_star", lambda: star.find_star("Vega")),
        ("brightest_stars_10", lambda: star.brightest_stars(10)), ("star_position_at", lambda: star.position_at(sirius, 2460000.5)),
        ("sidereal_sign", lambda: zodiac.sidereal_sign(123.456, JD)), ("find_all_aspects", lambda: aspect.find_all_aspects(10.0, 129.0)),
        ("daily_motion_mars", lambda: transit.daily_motion("Mars", JD)), ("next_ingress_mars", lambda: transit.next_ingress("Mars", JD)),
        ("icrs_to_mean_ecliptic_matrix", lambda: frames.icrs_to_mean_ecliptic_matrix(JD))]


def rust_record():
    """{bench: 1.1.0's ns}, from the benchmarks document."""
    out, scale = {}, {"ns": 1.0, "µs": 1e3, "ms": 1e6}
    for line in (ROOT / "docs" / "benchmarks-rust-v-cyrius.md").read_text(encoding="utf-8").splitlines():
        c = [x.strip() for x in line.split("|")]
        if len(c) > 3 and c[1].startswith("`"):
            value, unit = c[2].split()
            out[c[1].strip("`")] = float(value.replace(",", "")) * scale[unit]
    return out


def counts():
    """[(bench, {operation: how many})]. A sin and a cos of one angle are one sin_cos: the two are correctly rounded, so the bits are the same."""
    table, out, calls, more = benches(), [], [], {}
    for _, fn in table:                                          # so that what the model keeps between calls is there, as the port's tables are
        fn()
    num.use("count")
    for n in ("sin", "cos"):
        fn = num._impl[n]

        def counted(x, n=n, fn=fn):                              # named so that num.sin_cos sees a counting backend
            calls.append((n, x))
            return fn(x)
        num._impl[n] = counted

    def tally(kind, n):
        more[kind] = more.get(kind, 0) + n
    plain_add, plain_top, plain_term, plain_powers = summing.Kahan.add, top2013.evaluate, elp2000.Powers.term, elp2000.Powers.__init__

    def add(self, value):
        tally("Kahan addition", 1)
        plain_add(self, value)

    def evaluate(planet, t):
        args = T.port_top(top2013.NUMBER[planet])[1]
        tally("Kahan addition", sum(len(rows) for _, rows in args))
        tally("complex product", 2 * len(args) + 2 * 255 + 7)
        return plain_top(planet, t)

    def term(self, t):
        tally("complex product", len(t[0]) - 1)
        return plain_term(self, t)

    def powers(self, t):
        tally("complex product", sum(elp2000.KMAX))
        plain_powers(self, t)
    summing.Kahan.add, top2013.evaluate, elp2000.Powers.term, elp2000.Powers.__init__ = add, evaluate, term, powers
    for name, call in table:
        num.COUNTS.clear()
        calls.clear()
        more.clear()
        call()
        got = {k: v for k, v in num.COUNTS.items() if k not in ("sin", "cos")}
        sins, coss = {}, {}
        for n, x in calls:
            kind = sins if n == "sin" else coss
            kind[x] = kind.get(x, 0) + 1
        both = sum(min(c, coss.get(x, 0)) for x, c in sins.items())
        got |= {"sin_cos": got.get("sin_cos", 0) + both, "sin": sum(sins.values()) - both, "cos": sum(coss.values()) - both} | more
        out.append((name, {k: v for k, v in got.items() if v}))
    num.use("cr")
    summing.Kahan.add, top2013.evaluate, elp2000.Powers.term, elp2000.Powers.__init__ = plain_add, plain_top, plain_term, plain_powers
    return out


DRIVER = """# GENERATED by scripts/probes/p6_cost.py; the script rewrites it on every run.
# job.bin: for each form, 1,024 pairs of f64 (x, y). Prints each form's least round in picoseconds an operation.
include "lib/chrono.cyr"

const N = 1024;
const REPS = 4;
const ROUNDS = 51;
const FORMS = @FORMS@;

# The loop's own cost: a call that returns its argument.
fn floor_fn(x: f64, y: f64): f64 { return x; }

# The additions of a long series: each value is read, and the sum and its compensation are kept in memory, as a slot of TOP2013 is.
fn pass_kahan(p): i64 {
    var cell: f64[2];
    cell[0] = 0.0;
    cell[1] = 0.0;
    var i = 0;
    while (i < N) {
        var x: f64 = load64(p + i * 16);
        var y: f64 = x - cell[1];
        var t: f64 = cell[0] + y;
        cell[1] = (t - cell[0]) - y;
        cell[0] = t;
        i = i + 1;
    }
    return load64(&cell);
}

# Complex products, each with a factor read from memory.
fn pass_product(p): i64 {
    var re: f64 = 1.0;
    var im: f64 = 0.0;
    var i = 0;
    while (i < N) {
        var x: f64 = load64(p + i * 16);
        var y: f64 = load64(p + i * 16 + 8);
        var r: f64 = re * x - im * y;
        im = re * y + im * x;
        re = r;
        i = i + 1;
    }
    return load64(&re) ^ load64(&im);
}

# One round of one form: (nanoseconds, the results' xor, so no call is dropped).
fn round_of(form, p): (i64, i64) {
    var seen = 0;
    var rep = 0;
    var r: f64 = 0.0;
    var t0 = clock_now_ns();
    while (rep < REPS) {
        if (form == FORMS - 2) { seen = seen ^ pass_kahan(p); }
        if (form == FORMS - 1) { seen = seen ^ pass_product(p); }
        var i = 0;
        while (i < N && form < FORMS - 2) {
            var x: f64 = load64(p + i * 16);
            var y: f64 = load64(p + i * 16 + 8);
            if (form == 0) { r = floor_fn(x, y); }
@CASES@
            seen = seen ^ load64(&r);
            i = i + 1;
        }
        rep = rep + 1;
    }
    var t1 = clock_now_ns();
    return (t1 - t0, seen);
}

fn main(): i64 {
    alloc_init();
    var size = 0;
    var job = file_read_whole("job.bin", &size);
    if (job <= 0 || size != FORMS * N * 16) { return 2; }
    var best: i64[FORMS];
    var form = 0;
    var round = 0;
    var mix = 0;
    while (round < ROUNDS) {
        form = 0;
        while (form < FORMS) {
            var ns, seen = round_of(form, job + form * N * 16);
            if (round == 0 || ns < best[form]) { best[form] = ns; }
            mix = mix ^ seen;
            form = form + 1;
        }
        round = round + 1;
    }
    form = 0;
    while (form < FORMS) {
        print_num(best[form] * 1000 / (N * REPS));
        println("");
        form = form + 1;
    }
    if (mix == 1) { println("mix"); }
    return 0;
}

var p6_status = main();
sys_exit_group(p6_status);
"""


def timed():
    """{operation: ns}, less the floor for a call; the spread of the processes' minima; the floor."""
    WORK.mkdir(parents=True, exist_ok=True)
    rng, rows, cases = random.Random(606), [[(1.0, 1.0)] * 1024], []
    for k, (name, (call, draw)) in enumerate(PRIMS.items(), 1):
        if call or name == "sin_cos":
            body = f"r = {call};" if call else "var s, c = ganita_f64_sincos_cr(x); r = s + c;"
            cases.append(f"            if (form == {k}) {{ {body} }}")
        if name == "complex product":
            rows.append([(math.cos(a), math.sin(a)) for a in (rng.uniform(0.0, 6.2) for _ in range(1024))])
        else:
            rows.append([(draw(rng), draw(rng)) for _ in range(1024)])
    driver = DRIVER.replace("@FORMS@", str(len(rows))).replace("@CASES@", "\n".join(cases))
    (WORK / "p6.cyr").write_text(driver, encoding="utf-8")
    (WORK / "job.bin").write_bytes(array.array("Q", (M.bits(v) for form in rows for a in form for v in a)).tobytes())
    b = subprocess.run(["cyrius", "build", "build/p6/p6.cyr", "build/p6/p6"], cwd=ROOT, capture_output=True, text=True)
    if b.returncode or "warning" in (b.stdout + b.stderr).lower():
        raise SystemExit(b.stdout + b.stderr + "p6_cost: the driver did not build cleanly")
    runs = []
    for _ in range(7):
        r = subprocess.run(["taskset", "-c", "10", str(WORK / "p6")], cwd=WORK, capture_output=True, text=True, check=True)
        runs.append([int(x) / 1000 for x in r.stdout.split()])
    low, high = [min(c) for c in zip(*runs)], [max(c) for c in zip(*runs)]
    names = list(PRIMS)
    return ({p: low[k + 1] - (low[0] if k < len(names) - 2 else 0.0) for k, p in enumerate(names)}, {p: high[k + 1] / low[k + 1] - 1 for k, p in enumerate(names)}, low[0])


def shown(ns):
    return f"{ns:,.0f} ns" if ns < 1e3 else f"{ns / 1e3:,.1f} µs" if ns < 1e6 else f"{ns / 1e6:,.1f} ms"


def main(argv):
    table, rust = counts(), rust_record()
    if [n for n, _ in table] != list(rust):
        raise SystemExit(f"p6_cost: the benches are not the record's: {({n for n, _ in table} ^ set(rust))}")
    if argv[1:] == ["--counts"]:
        for name, n in table:
            print(f"  {name:34} " + "  ".join(f"{c:,} {p}" for p, c in sorted(n.items())))
        return 0
    before = os.getloadavg()[0]
    cost, wobble, floor = timed()
    after = os.getloadavg()[0]
    print(f"load average before and after: {before:.1f}, {after:.1f}" + ("" if max(before, after) <= QUIET else f"  (the host was not quiet, above {QUIET}: the figures below are an order)"))
    print(f"ns an operation, a call less the {floor:.1f} ns floor (spread of 7 processes' minima):")
    print("  " + ", ".join(f"{p} {cost[p]:.1f} ({wobble[p]:.0%})" for p in PRIMS))
    print("\n| Bench | Rust 1.1.0 | Operations | floor in Cyrius | floor / Rust |\n|---|---:|---|---:|---:|")
    for name, n in table:
        t = sum(c * cost[p] for p, c in n.items())
        ops = ", ".join(f"{c:,} {p}" for p, c in sorted(n.items(), key=lambda x: -x[1] * cost[x[0]])[:4]) or "none"
        print(f"| `{name}` | {shown(rust[name])} | {ops} | {shown(t)} | {t / rust[name]:.1f}× |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
