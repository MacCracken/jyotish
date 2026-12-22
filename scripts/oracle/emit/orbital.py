"""The golden module `orbital`, the bridge to falak (ADR 008), by model/orbital.py, which the truth gate holds to the exact values. Class C; the
refusals, with their variant and text, class A: falak's own words after 1.1.0's.

The rows run through falak's code, so they hold model/falak.py to falak 2.1.1's bits. The core replay (tests/golden/modules.txt) does not read this
module: the bridge's suite does, built with falak's bundle.
"""
import math
import random

import golden as G
from emit.calendar import given, outcome
from emit.positions import f, position
from model import orbital as O
from model import planetary as PL

SPECIAL = [math.nan, math.inf, -math.inf, 0.0, -0.0, 5e-324, 1e-300, 1e300, -1.0]


def emit():
    m = G.Module("orbital")
    rng = random.Random(81)
    anomalies = [(1.0, 0.5), (1.0, 0.0), (0.5, 0.25), (3.0, 0.9999), (-3.0, 0.9999), (1e-6, 0.999999), (math.pi, 0.5), (-math.pi, 0.5), (0.0, 0.3),
                 (-0.0, 0.3), (100.0, 0.1), (-1e6, 0.2), (1e-300, 0.99), (2.0, 1.0 - 2.0 ** -40)]
    refused = [(1.0, 1.0), (1.0, 1.5), (1.0, -0.1), (math.nan, 0.1), (math.inf, 0.1), (1.0, math.nan), (1.0, math.inf)]
    for x, e in anomalies + [(rng.uniform(-7.0, 7.0), rng.uniform(0.0, 0.97)) for _ in range(120)] + [(rng.uniform(-3.2, 3.2), 1.0 - math.exp(rng.uniform(-25.0, -2.0))) for _ in range(40)]:
        m.row("orbital::solve_kepler", "C", f(x, e), f(O.solve_kepler(x, e)))
    for x, e in refused:
        m.row("orbital::solve_kepler", "A", f(x, e), outcome(O.solve_kepler, x, e, kinds=""))
    jds = [2451545.0, 2415020.5, 2268923.5, 2634166.5, 990557.5, 3912515.5, 2461041.5, 2488069.5] + [rng.uniform(2268923.5, 2634166.5) for _ in range(18)]
    for jd in jds:
        for p in PL.PLANETS:
            at = [G.e("Planet", p), G.f(jd)]
            m.row("orbital::heliocentric_state", "C", at, given(lambda s: f(*s[0], *s[1]), O.heliocentric_state, p, jd))
            m.row("orbital::compute_position", "C", at, given(position, O.compute_position, p, jd))
    for p, jd in [("Sun", 2451545.0), ("Moon", 2451545.0), ("Sun", math.nan), ("Mars", math.nan), ("Jupiter", math.inf), ("Pluto", -math.inf),
                  ("Mercury", 1e300), ("Saturn", -1e300), ("Venus", 1e12), ("Neptune", -1e9),
                  ("Mercury", 1189514045.0)]:                                   # falak refuses the elements: an inclination past π
        for name in ("heliocentric_state", "compute_position"):
            m.row(f"orbital::{name}", "A", [G.e("Planet", p), G.f(jd)], outcome(getattr(O, name), p, jd, kinds=""))
    axes = [1.0, 1.524, 39.48, 0.387099, 5.2, 1e-3, 1e5, 3.8e91, 3.9e91] + SPECIAL + [math.exp(rng.uniform(-5.0, 9.0)) for _ in range(60)]
    for a in axes:
        m.row("orbital::orbital_period_days", "C", f(a), f(O.orbital_period_days(a)))
    speeds = [(1.0, 1.0), (0.3075, 0.387099), (1.0, -2.0), (3.0, 1.0), (2.0, 1.0), (0.0, 1.0), (1.0, 0.0), (1.0, -0.0), (-1.0, 1.0), (1e-300, 1.0), (1e300, -1.0)]
    speeds += [(x, 1.0) for x in SPECIAL] + [(1.0, x) for x in SPECIAL]
    for _ in range(80):
        a = math.exp(rng.uniform(-3.0, 7.0)) * rng.choice((1.0, 1.0, -1.0))
        speeds.append((a * rng.uniform(0.02, 1.98) if a > 0.0 else math.exp(rng.uniform(-4.0, 7.0)), a))
    for r, a in speeds:
        m.row("orbital::orbital_velocity_km_s", "C", f(r, a), f(O.orbital_velocity_km_s(r, a)))
    return m
