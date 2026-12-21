"""The golden module `nutation`: IAU 2000B, 2000A and 2006A, and the precessions, by the model (model/nutation.py), which the truth gate
holds to the exact values. The series and the place on the ecliptic take sines: class C. The precessions are polynomials: class B. The
frame bias is three numbers: class A.
"""
import math
import random

import golden as G
from model import nutation as NU

SPECIAL = [math.nan, math.inf, -math.inf]
JD_ERFA = 2400000.5 + 53736.0
IERS = [2415020.0, 2444239.5, 2451545.0, 2460676.5, 2488070.0]


def f(*xs):
    return [G.f(x) for x in xs]


def emit():
    m = G.Module("nutation")
    rng = random.Random(2000)
    jds = [2446895.5, 2451545.0, JD_ERFA, 2451545.0 + 3399.0, 2451545.0 - 3399.0, *IERS] + SPECIAL
    jds += [rng.uniform(2415020.0, 2488070.0) for _ in range(150)] + [rng.uniform(625000.0, 4270000.0) for _ in range(50)]
    for jd in jds:
        m.row("nutation::nutation_components", "C", f(jd), f(*NU.nutation_components(jd)))
        m.row("nutation::nutation_longitude", "C", f(jd), f(NU.nutation_longitude(jd)))
        m.row("nutation::nutation_obliquity", "C", f(jd), f(NU.nutation_obliquity(jd)))
        m.row("nutation::true_obliquity", "C", f(jd), f(NU.true_obliquity(jd)))
        m.row("nutation::annual_precession_rate", "B", f(jd), f(NU.annual_precession_rate(jd)))
        lon = rng.uniform(-720.0, 720.0)
        m.row("nutation::precess_longitude", "B", f(lon, jd), f(NU.precess_longitude(lon, jd)))
        m.row("nutation::deprecess_longitude", "B", f(lon, jd), f(NU.deprecess_longitude(lon, jd)))
    for jd in jds[:10] + jds[13:73]:
        m.row("nutation::nutation_components_2000a", "C", f(jd), f(*NU.nutation_components_2000a(jd)))
        m.row("nutation::nutation_components_2006a", "C", f(jd), f(*NU.nutation_components_2006a(jd)))
        m.row("nutation::true_obliquity_2006a", "C", f(jd), f(NU.true_obliquity_2006a(jd)))
    ts = [0.0, -0.0, 1.0, -1.0, 0.25, 3.0, -2.0, -22.13471595] + SPECIAL + [rng.uniform(-50.0, 50.0) for _ in range(150)]
    for t in ts:
        m.row("nutation::precession_longitude", "B", f(t), f(NU.precession_longitude(t)))
        m.row("nutation::precession_equatorial", "B", f(t), f(*NU.precession_equatorial(t)))
        m.row("nutation::precession_ecliptic", "B", f(t), f(*NU.precession_ecliptic(t)))
        m.row("nutation::precession_longitude_meeus", "B", f(t), f(NU.precession_longitude_meeus(t)))
        m.row("nutation::precession_equatorial_meeus", "B", f(t), f(*NU.precession_equatorial_meeus(t)))
    m.row("nutation::frame_bias", "A", ["n:"], f(*NU.frame_bias()))
    places = [(10.0, 40.0, -5.0), (250.0, -60.0, 3.0), (300.0, 0.5, 1.0), (149.48194, 6.68736, -22.13471595), (10.0, 0.0, 0.0), (0.0, 90.0, 1.0),
              (0.0, -90.0, -1.0), (math.nan, 0.0, 1.0)]
    places += [(rng.uniform(-360.0, 720.0), rng.uniform(-90.0, 90.0), rng.uniform(-30.0, 30.0)) for _ in range(200)]
    for lon, lat, t in places:
        m.row("nutation::precess_ecliptic_from_j2000", "C", f(lon, lat, t), f(*NU.precess_ecliptic_from_j2000(lon, lat, t)))
    for lon, lat, t in places[:108]:
        m.row("nutation::precess_ecliptic_to_j2000", "C", f(lon, lat, t), f(*NU.precess_ecliptic_to_j2000(lon, lat, t)))
    return m
