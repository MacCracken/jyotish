"""The golden module `top2013`: Jupiter to Pluto by TOP2013, by the model (model/top2013.py), which the truth gate holds to the exact sums of
the published terms. Class C; the refusals, with 1.1.0's messages, class A.
"""
import functools
import math
import random

import golden as G
from emit.calendar import given, outcome
from model import top2013 as TP

PLANETS = ("Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")
OTHERS = ("Sun", "Moon", "Mercury", "Venus", "Mars")
PLACES = (("planet_heliocentric", TP.planet_heliocentric), ("planet_heliocentric_j2000", TP.planet_heliocentric_j2000),
          ("planet_heliocentric_icrs", TP.planet_heliocentric_icrs))


def f(*xs):
    return [G.f(x) for x in xs]


def emit():
    m = G.Module("top2013")
    rng = random.Random(2013)
    whole, TP.evaluate = TP.evaluate, functools.cache(TP.evaluate)      # four functions of a date share its sums
    jds = [2451545.0, 2411545.0, 2431545.0, 2268923.5, 2634166.5, 2451545.0 - 4 * 365250.0, 2451545.0 + 4 * 365250.0, 1e300, -1e300, 1e7, -2406280.0, -2406270.0, 2e7, -3e7]
    jds += [rng.uniform(2268923.5, 2634166.5) for _ in range(14)] + [rng.uniform(990557.5, 3912515.5) for _ in range(6)]
    for p in PLANETS:
        for jd in jds:
            m.row("top2013::elliptic_elements", "C", [G.e("Planet", p), G.f(jd)], given(lambda v: f(*v), TP.elliptic_elements, p, jd))
            for name, fn in PLACES:
                m.row(f"top2013::{name}", "C", [G.e("Planet", p), G.f(jd)], given(lambda v: f(*v), fn, p, jd))
            on = jd + rng.uniform(-1.0, 1.0)
            m.row("top2013::planet_heliocentric_on", "C", [G.e("Planet", p), *f(jd, on)], given(lambda v: f(*v), TP.planet_heliocentric_on, p, jd, on))
    TP.evaluate = whole
    for p, jd in [(p, 2451545.0) for p in OTHERS] + [(p, jd) for p in ("Jupiter", "Sun") for jd in (math.nan, math.inf, -math.inf)]:
        m.row("top2013::elliptic_elements", "A", [G.e("Planet", p), G.f(jd)], outcome(TP.elliptic_elements, p, jd, kinds="f" * 6))
        for name, fn in PLACES:
            m.row(f"top2013::{name}", "A", [G.e("Planet", p), G.f(jd)], outcome(fn, p, jd, kinds="fff"))
    for theta in [0.0, TP.MU * -4.0, TP.MU * 0.123456, TP.MU * 0.5] + [rng.uniform(-2.0, 2.0) for _ in range(6)]:
        table = TP.ExpTable(theta)
        for k in [0, 1, 15, 16, 255, 256, 257, 65535, 65536, 435359, 508025, 524287] + [rng.randrange(1 << 19) for _ in range(8)]:
            m.row("top2013::ExpTable::get", "C", [G.f(theta), G.i(k)], f(*table.get(k)))
    for _ in range(120):
        ex, ap, si, om = rng.uniform(0.0, 0.3), rng.uniform(-math.pi, math.pi), rng.uniform(0.0, 0.2), rng.uniform(-math.pi, math.pi)
        el = (rng.uniform(5.0, 40.0), rng.uniform(-7.0, 7.0), ex * math.cos(ap), ex * math.sin(ap), si * math.cos(om), si * math.sin(om))
        m.row("top2013::ellxyz", "C", f(*el), f(*TP.ellxyz(el)))
    for el in ((1.0, 0.5, 0.0, 0.0, 0.0, 0.0), (1.0, 0.0, 0.9, 0.0, 0.0, 0.0), (5.0, 1.0, 0.8, 0.8, 0.0, 0.0), (math.nan, 1.0, 0.1, 0.1, 0.0, 0.0)):
        m.row("top2013::ellxyz", "C", f(*el), f(*TP.ellxyz(el)))
    return m
