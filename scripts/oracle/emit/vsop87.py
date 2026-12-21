"""The golden module `vsop87`: the planets' heliocentric places of date from VSOP87D, by the model (model/vsop87.py), which the truth gate
holds to the exact sums of the published terms. Class C; a body VSOP87 has not is refused with 1.1.0's message, class A.
"""
import math
import random

import golden as G
from emit.calendar import given, outcome
from model import vsop87 as VS

PLANETS = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def emit():
    m = G.Module("vsop87")
    rng = random.Random(1987)
    jds = [2451545.0, 2451545.0 - 365250.0, 2451545.0 + 365250.0, 2451179.5, 2268923.5, 2634166.5, math.nan, math.inf, -math.inf, 1e300]
    jds += [rng.uniform(2268923.5, 2634166.5) for _ in range(34)] + [rng.uniform(990557.5, 3912515.5) for _ in range(16)]
    for jd in jds:
        m.row("vsop87::earth_heliocentric", "C", [G.f(jd)], [G.f(x) for x in VS.earth_heliocentric(jd)])
        for p in PLANETS:
            m.row("vsop87::planet_heliocentric", "C", [G.e("Planet", p), G.f(jd)], given(lambda v: [G.f(x) for x in v], VS.planet_heliocentric, p, jd))
    for p in ("Sun", "Moon", "Pluto"):
        for jd in (2451545.0, math.nan):
            m.row("vsop87::planet_heliocentric", "A", [G.e("Planet", p), G.f(jd)], outcome(VS.planet_heliocentric, p, jd, kinds="fff"))
    return m
