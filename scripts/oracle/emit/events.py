"""The golden modules `event`, `synodic`, which is event's conjunctions and oppositions, and `phase`, by their models, which the truth gate holds to the exact values. The seasons and phases, with the
angles 1.1.0 documents for each, and the refusals are class A; a search's window, class B; an elongation and what is read off it, class C;
what a search finds, class D.
"""
import functools
import math
import random
import re

import golden as G
import rustsrc as R
from emit.calendar import outcome
from model import event as EV
from model import phase as PH
from model.num import JyotishError

J2000 = 2451545.0
BODIES = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")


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


def cached(module):
    """The module's places kept while its rows are made: the searches of one date share them. Returns what puts the module back."""
    whole = module.aberrated_lon_lat
    module.aberrated_lon_lat = functools.cache(whole)
    return lambda: setattr(module, "aberrated_lon_lat", whole)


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
