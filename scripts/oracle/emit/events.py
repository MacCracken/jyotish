"""The golden modules `event`, `synodic`, which is event's conjunctions and oppositions, `phase`, `transit`, `station`, which is transit's
stations, `phenomena`, `stations`, which is phenomena's, `riseset` and `eclipse`, by their models, which the truth gate holds to the exact values. The seasons and
phases, with the angles 1.1.0 documents for each, and the refusals are class A; a search's window, class B; an elongation, a motion and what
is read off them, class C; what a search finds, class D. The searches that take the model seconds are asked for some weeks before what they
find.
"""
import functools
import math
import random
import re

import golden as G
import rustsrc as R
from emit.calendar import given, outcome
from model import calendar as CA
from model import eclipse as EC
from model import event as EV
from model import phase as PH
from model import phenomena as PN
from model import riseset as RI
from model import transit as TR
from model.num import JyotishError

J2000 = 2451545.0
BODIES = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")

# Some weeks before each planet turns retrograde.
WEEKS_BEFORE = {"Mercury": J2000, "Venus": 2460108.5, "Mars": 2460610.5, "Jupiter": 2460552.5, "Saturn": 2460450.5, "Uranus": 2460514.5, "Neptune": 2460453.5, "Pluto": 2460392.5}


def f(*xs):
    return [G.f(x) for x in xs]


def beside(x, *more):
    """x, the numbers next to it, and x a little before and after."""
    return [x, math.nextafter(x, -math.inf), math.nextafter(x, math.inf), *(x + d for d in more)]


def found(tokens, fn, *args):
    """The tokens of what a search finds, or of its refusal."""
    try:
        return "D", tokens(fn(*args))
    except JyotishError:
        return "A", outcome(fn, *args, kinds="")


def cached(module, name="aberrated_lon_lat"):
    """The module's places kept while its rows are made: the searches of one date share them. Returns what puts the module back."""
    whole = getattr(module, name)
    setattr(module, name, functools.cache(whole))
    return lambda: setattr(module, name, whole)


def body(b, jd):
    return [G.e("Planet", b), G.f(jd)]


def emit_event():
    m = G.Module("event")
    rng = random.Random(27)
    text = (R.SRC / "event.rs").read_text(encoding="utf-8")
    for s in EV.SEASONS:
        angle = float(re.search(rf"\(Sun at (\d+)° longitude\)\.\n\s*{s},", text)[1])
        m.row("Season::target_longitude", "A", [G.e("Season", s)], f(angle))
        m.row("Season::to_string", "A", [G.e("Season", s)], [G.s(EV.TEXT[s])])
    for s in EV.SEASONS:
        at = EV.next_season(s, J2000)
        dates = [J2000, 2437800.5, 2460310.5, 1e16, *([1e300] if s == "WinterSolstice" else []), math.nan, math.inf, -math.inf, *beside(at, -1e-8, 1e-8, -19.0, 0.5), *(rng.uniform(990557.5, 3912515.5) for _ in range(20))]
        for jd in dates:
            kind, out = found(lambda x: f(x), EV.next_season, s, jd)
            m.row("event::next_season", kind, [G.e("Season", s), G.f(jd)], out)
    seasons = lambda got: [t for s, at in got for t in (G.e("Season", s), G.f(at))]  # noqa: E731
    for jd in [J2000, 2451700.0, 2451900.0, 2451910.4999, 2451910.5, 1e12, -1e12, math.nan, math.inf, *(rng.uniform(990557.5, 3912515.5) for _ in range(20))]:
        kind, out = found(seasons, EV.seasons_of_year, jd)
        m.row("event::seasons_of_year", kind, f(jd), out)
    return m


def emit_synodic():
    m = G.Module("synodic")
    rng = random.Random(28)
    for a in BODIES:
        for b in BODIES:
            if a != b:
                m.row("event::synodic_search_span", "B", [G.e("Planet", a), G.e("Planet", b)], f(*EV.synodic_search_span(a, b)))
    back = cached(EV)
    synodic = lambda e: [G.e("Planet", e[0]), G.e("Planet", e[1]), *f(e[2], e[3]), G.i(int(e[4]))]  # noqa: E731
    both, conj, opp = ("next_conjunction", "next_opposition"), ("next_conjunction",), ("next_opposition",)
    asked = [(both, a, b, J2000) for a, b in (("Sun", "Moon"), ("Venus", "Moon"), ("Moon", "Jupiter"), ("Sun", "Mercury"), ("Sun", "Venus"), ("Venus", "Jupiter"), ("Jupiter", "Sun"),
                                              ("Mars", "Sun"), ("Sun", "Neptune"), ("Pluto", "Sun"))]
    asked += [(both, a, b, rng.uniform(2268923.5, 2634166.5)) for a, b in (("Moon", "Sun"), ("Mercury", "Moon"), ("Jupiter", "Sun"), ("Mars", "Sun"))]
    asked += [(conj, a, b, J2000) for a, b in (("Mercury", "Venus"), ("Venus", "Mars"), ("Mars", "Saturn"))]
    # Two outer planets take decades to meet, in thousands of steps of the model: these are asked for some months before.
    asked += [(conj, "Jupiter", "Saturn", 2458900.5), (opp, "Jupiter", "Saturn", 2455200.5), (conj, "Saturn", "Uranus", 2447000.5), (opp, "Saturn", "Uranus", 2454700.5), (conj, "Uranus", "Neptune", 2448900.5)]
    # Past another and back within a step, from four places in it, and again from the first of the two; a wait longer than 1.1.0's window; a date too far (A19 to A21).
    asked += [(conj, "Mercury", "Venus", 2452213.2 - 3.0 * k) for k in range(4)] + [(conj, "Mercury", "Mars", 2461942.5), (opp, "Mercury", "Saturn", 2431435.0)]
    asked += [(conj, "Mercury", "Venus", EV.next_conjunction("Mercury", "Venus", 2452210.0)[2]), (conj, "Mars", "Jupiter", 2461395.5), (both, "Sun", "Moon", 1e14), (conj, "Mars", "Venus", -1e16)]
    asked += [(both, "Mars", "Mars", J2000), (both, "Sun", "Moon", math.nan), (both, "Sun", "Jupiter", math.inf), (both, "Moon", "Venus", math.inf)]
    for names, a, b, jd in asked:
        for name in names:
            kind, out = found(synodic, getattr(EV, name), a, b, jd)
            m.row(f"event::{name}", kind, [G.e("Planet", a), G.e("Planet", b), G.f(jd)], out)
    back()
    return m


def emit_phase():
    m = G.Module("phase")
    rng = random.Random(49)
    text = (R.SRC / "phase.rs").read_text(encoding="utf-8")
    shown = {}
    for p in PH.TARGET:
        shown[p] = re.sub(r"(?<!^)(?=[A-Z])", " ", p)
        angle = float(re.search(rf"/// \| {shown[p]} +\| (\d+)°", text)[1])
        m.row("LunarPhase::target_elongation", "A", [G.e("LunarPhase", p)], f(angle))
        m.row("LunarPhase::to_string", "A", [G.e("LunarPhase", p)], [G.s(shown[p])])
    back = cached(PH)
    info = lambda x: [G.e("LunarPhase", x[0]), *f(x[1], x[2])]  # noqa: E731
    near = []
    for p in PH.TARGET:
        at = PH.next_phase(p, J2000)[1]
        near += beside(at, -0.01, 0.01, -3.6)
        dates = [J2000, 2443185.5, 2467630.5, 2423400.5, math.nan, math.inf, *beside(at, -1e-8, 1e-8, -3.0, 1.0, 29.0), *(rng.uniform(990557.5, 3912515.5) for _ in range(20))]
        for jd in dates:
            kind, out = found(info, PH.next_phase, p, jd)
            m.row("phase::next_phase", kind, [G.e("LunarPhase", p), G.f(jd)], out)
    for jd in [J2000, math.nan, -math.inf, near[0], near[7], *(rng.uniform(990557.5, 3912515.5) for _ in range(15))]:
        kind, out = found(lambda got: [t for x in got for t in info(x)], PH.next_four_phases, jd)
        m.row("phase::next_four_phases", kind, f(jd), out)
    dates = [J2000, 2423436.7, 2423436.5, 2423396.6, 1e12, -1e12, 1e300, math.nan, math.inf, -math.inf, *near, *(rng.uniform(990557.5, 3912515.5) for _ in range(80))]
    for jd in dates:
        m.row("phase::phase_angle", "C", f(jd), f(PH.phase_angle(jd)))
        m.row("phase::current_phase", "C", f(jd), [G.e("LunarPhase", PH.current_phase(jd))])
        m.row("phase::lunation_number", "C", f(jd), [G.i(PH.lunation_number(jd))])
    back()
    return m


def emit_transit():
    m = G.Module("transit")
    rng = random.Random(77)
    text = (R.SRC / "transit.rs").read_text(encoding="utf-8")
    for name, *_ in next(e for e in R.enums("transit.rs") if e[0] == "MotionState")[4]:
        shown = re.search(rf'Self::{name} => write!\(f, "([^"]*)"\)', text)[1]
        m.row("MotionState::to_string", "A", [G.e("MotionState", name)], [G.s(shown)])
    back = cached(TR, "apparent_longitude")
    for b in BODIES:
        m.row("transit::station_threshold", "A", [G.e("Planet", b)], f(TR.THRESHOLD[b]))
        for jd in [J2000, 2460310.5, *(rng.uniform(1356173.5, 3547272.5) for _ in range(6))] + ([math.nan] if b in ("Sun", "Moon", "Mars") else [math.inf] if b in ("Jupiter", "Pluto") else []):
            for name in ("daily_motion", "motion_state") if math.isinf(jd) else ("daily_motion", "longitude_rate", "motion_state"):
                kind, out = found(lambda x: [G.e("MotionState", x)] if isinstance(x, str) else f(x), getattr(TR, name), b, jd)
                m.row(f"transit::{name}", "C" if kind == "D" else kind, body(b, jd), out)
    # Ingresses: a planet that goes back over a sign's beginning too, and the slow ones from some months before.
    asked = [(b, jd) for b, n in (("Moon", 12), ("Sun", 12), ("Mercury", 5), ("Venus", 6), ("Mars", 3), ("Jupiter", 2)) for jd in [J2000, *(rng.uniform(1356173.5, 3547272.5) for _ in range(n))]]
    asked += [("Mercury", 2460035.5 + 10.0 * k) for k in range(8)] + [("Sun", 2460380.5), ("Saturn", 2460700.5), ("Uranus", 2460800.5), ("Uranus", 2460900.5), ("Neptune", 2460700.5), ("Neptune", 2460900.5),
                                                                       ("Pluto", 2460000.5), ("Pluto", 2460050.5), ("Pluto", 2460500.5), ("Sun", math.nan), ("Moon", -math.inf), ("Pluto", math.inf)]
    # Over a sign's edge and back within a step, from four places in it; each answer asked again; a date too far (A19, A21).
    asked += [("Mercury", 2440590.5 - 0.7 * k) for k in range(4)] + [("Mars", 2437334.0), ("Jupiter", 2354199.0)]
    for b, jd in (("Sun", J2000), ("Mercury", 2440589.5), ("Moon", J2000)):
        for _ in range(4):
            jd = TR.next_ingress(b, jd)[1]
            asked.append((b, jd))
    asked += [("Sun", 1e13), ("Moon", 1e14), ("Mercury", -1e16)]
    retro = 0
    for b, jd in asked:
        kind, out = found(lambda x: [G.e("Sign", x[0]), G.f(x[1])], TR.next_ingress, b, jd)
        m.row("transit::next_ingress", kind, body(b, jd), out)
        if kind == "D":
            i, j = (TR.SIGNS.index(s) for s in (TR.next_ingress(b, jd)[0], TR.sign_of(TR.apparent_longitude(b, jd))[0]))
            retro += i == (j - 1) % 12
    if retro < 3:
        raise ValueError(f"events.py: only {retro} of the ingresses are retrograde")
    back()
    return m


def emit_station():
    m = G.Module("station")
    rng = random.Random(78)
    back = cached(TR, "apparent_longitude")
    # Each planet's from some weeks before it, as the model takes seconds to go round a whole loop; from just after one, when the
    # planet is retrograde, and from other centuries for some; and the states about them. tests/transit.tcyr has the search that finds none.
    for b, start in WEEKS_BEFORE.items():
        first = TR.next_retrograde_station(b, start)
        if first - start > 60.0:
            raise ValueError(f"events.py: {b} has no station in the weeks after {start}")
        more = [first + 3.0] if b in ("Mercury", "Jupiter") else []
        more += [rng.uniform(1356173.5, 3547272.5) for _ in range(3 if b == "Mercury" else 1 if b in ("Venus", "Saturn", "Neptune") else 0)]
        for jd in [start, first - 2.0, *more]:
            m.row("transit::next_retrograde_station", "D", body(b, jd), f(TR.next_retrograde_station(b, jd)))
        for d in (-40.0, -8.0, -5.0, -2.0, -0.6, 0.0, 0.6, 2.0, 5.0, 8.0, 20.0, 40.0, 60.0, 75.0):
            m.row("transit::motion_state", "C", body(b, first + d), [G.e("MotionState", TR.motion_state(b, first + d))])
    for b, jd in (("Sun", J2000), ("Moon", J2000), ("Saturn", math.inf)):
        m.row("transit::next_retrograde_station", "A", body(b, jd), outcome(TR.next_retrograde_station, b, jd, kinds=""))
    back()
    return m


def happening(e):
    """The tokens of a PhenomenonEvent."""
    return [G.e("Planet", e[0]), G.e("Phenomenon", e[1]), *f(*e[2:])]


def emit_phenomena():
    m = G.Module("phenomena")
    rng = random.Random(116)
    text = (R.SRC / "phenomena.rs").read_text(encoding="utf-8")
    for name, *_ in next(e for e in R.enums("phenomena.rs") if e[0] == "Phenomenon")[4]:
        shown = re.search(rf'Self::{name} => write!\(f, "([^"]*)"\)', text)[1]
        m.row("Phenomenon::to_string", "A", [G.e("Phenomenon", name)], [G.s(shown)])
    back, back_pair = cached(PN), cached(TR, "apparent_longitude")
    planets = BODIES[2:]
    for b in planets:
        for jd in [J2000, 2460310.5, *(rng.uniform(1356173.5, 3547272.5) for _ in range(12))] + ([math.nan] if b == "Venus" else []):
            m.row("phenomena::elongation_from_sun", "C", body(b, jd), given(f, PN.elongation_from_sun, b, jd))
    # Greatest elongations: from J2000.0, from before, at and just after one, and from other centuries.
    top = PN.next_greatest_elongation("Mercury", 2460380.0)[2]
    asked = [("next_greatest_elongation", "Mercury", jd) for jd in [J2000, 2460380.0, *beside(top, -0.4, -0.1, -2.0, -1e-7, 1e-7), rng.uniform(1356173.5, 3547272.5)]]
    asked += [("next_greatest_elongation", "Venus", jd) for jd in (2460090.5, rng.uniform(1356173.5, 3547272.5))]
    # The outer planets go a year from one to the next, and the model takes its time: from some weeks before.
    asked += [("next_opposition", b, jd) for b, jd in (("Jupiter", J2000), ("Mars", 2459100.5), ("Jupiter", 2460610.5), ("Saturn", 2460520.5), ("Uranus", 2460590.5), ("Neptune", 2460530.5), ("Pluto", 2460470.5))]
    asked += [("next_conjunction", b, jd) for b, jd in (("Mercury", J2000), ("Mercury", 2460380.0), ("Venus", J2000), ("Venus", 2460440.5), ("Mars", 2460250.5), ("Jupiter", 2460430.5), ("Saturn", 2460340.5),
                                                        ("Uranus", 2460420.5), ("Neptune", 2460360.5), ("Pluto", 2460310.5))]
    for name, b in (("next_opposition", "Mars"), ("next_conjunction", "Venus")):
        at = getattr(PN, name)(b, {"Mars": 2459100.5, "Venus": 2460440.5}[b])[2]
        asked += [(name, b, at - d) for d in (1e-5, 4.9, 5.0, 5.1)]
    asked += [(name, b, J2000) for name in ("next_greatest_elongation", "next_opposition", "next_conjunction", "next_station") for b in ("Sun", "Moon")]
    asked += [("next_greatest_elongation", "Mars", J2000), ("next_opposition", "Venus", J2000), ("next_opposition", "Mercury", J2000)]
    asked += [(name, "Saturn", math.inf) for name in ("next_opposition", "next_conjunction", "next_station")]
    asked += [(name, "Mercury", jd) for name in ("next_greatest_elongation", "next_conjunction", "next_station") for jd in (1e14, -1e17)] + [("next_opposition", "Mars", 1e14)]
    asked += [("next_conjunction", "Mercury", PN.next_conjunction("Mercury", 2460380.0)[2]), ("next_station", "Mercury", PN.next_station("Mercury", 2460380.0)[2])]
    for name, b, jd in asked:
        kind, out = found(happening, getattr(PN, name), b, jd)
        m.row(f"phenomena::{name}", kind, body(b, jd), out)
    for b, jd in (("Sun", J2000), ("Moon", J2000), ("Pluto", math.inf)):
        m.row("phenomena::elongation_from_sun", "A", body(b, jd), outcome(PN.elongation_from_sun, b, jd, kinds=""))
    back()
    back_pair()
    return m


def emit_stations():
    """phenomena's own: each planet's next of either kind, from some weeks before one it turns retrograde at, and after it."""
    m = G.Module("stations")
    back, back_pair = cached(TR, "apparent_longitude"), cached(PN)
    for b, start in WEEKS_BEFORE.items():
        first = PN.next_station(b, start)
        m.row("phenomena::next_station", "D", body(b, start), happening(first))
        m.row("phenomena::next_station", "D", body(b, first[2] + 3.0), happening(PN.next_station(b, first[2] + 3.0)))
    back()
    back_pair()
    return m


def grazing(rng, n):
    """Days and places at which a body's highest or lowest that day is within 0.05° of the horizon."""
    out = []
    while len(out) < n:
        b, y, mo, d, lon = rng.choice(("Sun", "Moon", "Mercury", "Venus", "Mars")), rng.randrange(1900, 2100), rng.randrange(1, 13), rng.randrange(1, 29), rng.uniform(-180.0, 180.0)
        day = RI.Day(b, CA.gregorian_to_jd(y, mo, d, 0, 0, 0.0), 0.0, lon)
        m, above, north, off = rng.random(), rng.random() < 0.5, rng.choice((-1.0, 1.0)), rng.uniform(-0.05, 0.05)
        for _ in range(4):
            h = day.hour_angle_dec(m)[0]
            m -= (h if above else TR.half_turn(h - 180.0)) / 361.0
        dec, h0 = RI.interpolate(day.dec, m), RI.interpolate(day.h0, m)
        lat = dec + north * (90.0 - h0 - off) if above else north * (90.0 + h0 + off) - dec
        if 0.0 <= m < 1.0 and abs(lat) < 89.9:
            out.append((b, y, mo, d, lat, lon))
    return out


def emit_riseset():
    m = G.Module("riseset")
    rng = random.Random(15)
    for x in [0.0, -0.0, 0.5, -0.3, 1.3, 1.0, -1.0, 7.25, -1e-20, math.nan, math.inf, *(rng.uniform(-3.0, 3.0) for _ in range(40))]:
        m.row("riseset::normalize_m", "B", f(x), f(RI.normalize_m(x)))
    for b, d in [("Moon", 0.00257), ("Moon", 0.0024), ("Sun", 0.983), ("Sun", 1.017), ("Venus", 0.27), ("Mars", 0.5), ("Pluto", 34.0), ("Moon", math.nan)]:
        m.row("riseset::standard_altitude", "C", [G.e("Planet", b), G.f(d)], f(RI.standard_altitude(b, d)))
    # 1.1.0's tests' places; the Moon's month with a day without a rise; the poles and their circles; every body at random.
    asked = [("Sun", 2000, 1, 1, 51.5, -0.1), ("Sun", 2000, 3, 20, 0.0, 0.0), ("Moon", 2000, 1, 1, 51.5, -0.1), ("Mars", 2000, 1, 1, 51.5, -0.1), ("Venus", 1988, 3, 20, 42.3333, -71.0833),
             ("Sun", 2024, 5, 17, 69.65, 18.96), ("Sun", 2024, 5, 18, 69.65, 18.96), ("Sun", 2024, 7, 25, 69.65, 18.96), ("Moon", 2024, 6, 10, -45.0, 170.0), ("Sun", 2024, 6, 21, 78.2, 15.6),
             ("Sun", 2024, 12, 21, 78.2, 15.6), ("Sun", 2024, 6, 21, 90.0, 0.0), ("Sun", 2024, 3, 20, 90.0, 0.0), ("Sun", 2024, 3, 20, -90.0, 0.0), ("Moon", 2024, 6, 10, 90.0, 0.0), ("Sun", 2024, 6, 21, 66.0, 0.0),
             ("Sun", 1600, 2, 29, 45.0, 540.0), ("Moon", -1000, 7, 4, 30.0, -500.0), ("Sun", 5000, 7, 4, -30.0, 100.0)]
    asked += [("Moon", 2024, 2, d, 51.48, 0.0) for d in range(1, 30)]
    asked += [(b, rng.randrange(1500, 2500), rng.randrange(1, 13), rng.randrange(1, 29), rng.uniform(-72.0, 72.0), rng.uniform(-180.0, 180.0))
              for b, n in (("Sun", 25), ("Moon", 25), *((p, 4) for p in BODIES[2:])) for _ in range(n)]
    asked += [("Sun", 2024, 1, 1, 91.0, 0.0), ("Sun", 2024, 1, 1, -90.5, 0.0), ("Sun", 2024, 1, 1, 0.0, math.nan), ("Sun", 2024, 1, 1, math.nan, 0.0), ("Moon", 2024, 1, 1, 0.0, math.inf),
              ("Sun", 2023, 2, 29, 51.5, 0.0), ("Moon", 2024, 13, 1, 51.5, 0.0), ("Mars", 2024, 4, 31, 51.5, 0.0), ("Sun", 2024, 1, 0, 51.5, 0.0)]
    # Stays of minutes above the horizon, or under it (A23).
    asked += [("Venus", 2017, 11, 10, 79.06972, 0.0)] + [("Sun", 2024, 5, d, s * (68.0 + 0.02 * k), 18.96) for d in (24, 25) for s in (1.0, -1.0) for k in range(4)]
    asked += grazing(rng, 60)
    none = 0
    for b, y, mo, d, lat, lon in asked:
        kind, out = found(lambda got: [t for x in got for t in (["n:"] if x is None else f(x))], RI.rise_set_transit, b, y, mo, d, lat, lon)
        none += out.count("n:")
        m.row("riseset::rise_set_transit", kind, [G.e("Planet", b), G.i(y), G.i(mo), G.i(d), *f(lat, lon)], out)
    if none < 15:
        raise ValueError(f"events.py: only {none} events that do not happen")
    return m


def emit_eclipse():
    m = G.Module("eclipse")
    rng = random.Random(54)
    text = (R.SRC / "eclipse.rs").read_text(encoding="utf-8")
    for name, *_ in next(e for e in R.enums("eclipse.rs") if e[0] == "EclipseType")[4]:
        shown = re.search(rf'Self::{name} => write!\(f, "([^"]*)"\)', text)[1]
        m.row("EclipseType::to_string", "A", [G.e("EclipseType", name)], [G.s(shown)])
        jd, mag, gamma = rng.uniform(990557.5, 3912515.5), rng.uniform(0.0, 2.0), rng.uniform(-1.6, 1.6)
        m.row("Eclipse::to_string", "A", [G.e("EclipseType", name), *f(jd, mag, gamma)],
              [G.s(f"{shown} at JD {G.rust_fixed(jd, 4)} (mag={G.rust_fixed(mag, 4)}, gamma={G.rust_fixed(gamma, 4)})")])
    ecl = lambda x: [G.e("EclipseType", x[0]), *f(*x[1:])]  # noqa: E731
    for _ in range(150):
        solar = rng.random() < 0.5
        k = float(rng.randrange(-25000, 25000)) + (0.0 if solar else 0.5)
        got = EC.syzygy(k, solar)
        m.row("eclipse::syzygy", "C", [G.f(k), G.i(int(solar))], f(*got[:3]) if got else ["n:"])
    # The kinds on either side of each of Meeus's limits.
    near = lambda x: (math.nextafter(x, -math.inf), x, math.nextafter(x, math.inf))  # noqa: E731
    solar = [(g, u) for u in (-0.0132, -0.0, 0.0, 0.002, *near(0.0047), 0.0147) for g in (0.0, 0.5, *near(0.9972), 0.9972 + abs(u) / 2.0, *near(0.9972 + abs(u)), *near(1.5433 + u), 1.6)]
    solar += [(g, x) for g in (0.1, 0.7, 0.99) for x in near(0.00464 * math.sqrt(1.0 - g * g))]
    for g, u in solar:
        for sign in (1.0, -1.0):
            jde = rng.uniform(2268923.5, 2634166.5)
            got = EC.classify_solar(jde, sign * g, u, EC.lunar_distance_km(jde))
            m.row("eclipse::classify_solar", "C", f(jde, sign * g, u), [G.e("EclipseType", got[0]), G.f(got[1])] if got else ["n:"])
    lunar = [(g, u) for u in (-0.0132, 0.0, 0.0147) for g in (0.0, 0.3, *near(1.0128 - u - 0.5450), *near(1.0128 - u), 1.2, *near(1.5573 + u), 1.6)]
    for g, u in lunar:
        for sign in (1.0, -1.0):
            got = EC.classify_lunar(0.0, sign * g, u, 0.0)
            m.row("eclipse::classify_lunar", "B", f(sign * g, u), [G.e("EclipseType", got[0]), G.f(got[1])] if got else ["n:"])
    for solar in (True, False):
        name, at = ("eclipse::next_solar_eclipse", "eclipse::next_lunar_eclipse")[not solar], EC.next_eclipse(J2000, solar)[1]
        dates = [J2000, J2000 - 30.0, *beside(at, -1e-6, 1e-6, -29.0), 1e6, 1e7, 1e9, 1e12, -1e9, 1e300, -1e300, math.nan, math.inf, -math.inf, *(rng.uniform(990557.5, 3912515.5) for _ in range(60))]
        for jd in dates:
            kind, out = found(ecl, EC.next_eclipse, jd, solar)
            m.row(name, kind, f(jd), out)
    for year in [2000, 1935, 2011, 1982, 0, -1000, 5000, 20000, 25000, 26000, -30000, -55000, -57000, 100000, -100000, *(rng.randrange(-2000, 4000) for _ in range(30))]:
        kind, out = found(lambda got: [G.i(len(got)), *(t for x in got for t in ecl(x))], EC.eclipses_in_year, year)
        m.row("eclipse::eclipses_in_year", kind, [G.i(year)], out)
    return m
