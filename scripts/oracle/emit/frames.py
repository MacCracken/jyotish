"""The golden module `frames`: rotation matrices, the frame bias, the IAU 2006 precession matrix, and the ICRS, FK5 and VSOP87 ties, by the
model (model/frames.py), which the truth gate holds to the exact values. A matrix is its nine elements by rows. Products and transposes are
classes B and A; what takes a sine, class C.
"""
import math
import random

import golden as G
from model import frames as FR

SPECIAL = [math.nan, math.inf, -math.inf]
JD_ERFA_BP06 = 2400000.5 + 50123.9999


def f(*xs):
    return [G.f(x) for x in xs]


def flat(m):
    return [x for row in m for x in row]


def mat(a):
    return (tuple(a[0:3]), tuple(a[3:6]), tuple(a[6:9]))


def angle(rng):
    return rng.choice((rng.uniform(-math.pi, math.pi), rng.choice((-1.0, 1.0)) * 10.0 ** rng.uniform(-12.0, -1.0), rng.uniform(-50.0, 50.0), 0.0))


def rotation(rng):
    return flat(FR.mat_mul(FR.mat_mul(FR.r3(angle(rng)), FR.r1(angle(rng))), FR.r3(angle(rng))))


def vec(rng, lo, hi):
    z, t = rng.uniform(-1.0, 1.0), rng.uniform(0.0, 2.0 * math.pi)
    s, k = math.sqrt(1.0 - z * z), 10.0 ** rng.uniform(math.log10(lo), math.log10(hi))
    return (k * s * math.cos(t), k * s * math.sin(t), k * z)


def emit():
    m = G.Module("frames")
    rng = random.Random(1998)
    mats = [rotation(rng) for _ in range(150)] + [[float(rng.randint(-9, 9)) for _ in range(9)] for _ in range(20)]
    mats += [[math.nan] + [0.0] * 8, [math.inf, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], [-0.0] * 9]
    for k, a in enumerate(mats):
        b = mats[(7 * k + 3) % len(mats)]
        m.row("frames::mat_mul", "B", f(*a, *b), f(*flat(FR.mat_mul(mat(a), mat(b)))))
        v = vec(rng, 1e-3, 1e3) if k % 9 else (math.nan, 0.0, -0.0)
        m.row("frames::mat_vec", "B", f(*a, *v), f(*FR.mat_vec(mat(a), v)))
        m.row("frames::transpose", "A", f(*a), f(*flat(FR.transpose(mat(a)))))
    angles = [0.0, -0.0, math.pi, -math.pi / 2.0, 1e-300] + SPECIAL + [angle(rng) for _ in range(120)]
    for x in angles:
        for name, fn in (("r1", FR.r1), ("r2", FR.r2), ("r3", FR.r3)):
            m.row(f"frames::{name}", "C", f(x), f(*flat(fn(x))))
    ws = [(0.0, 0.0, 0.0), (-0.0, 0.0, 0.0), (1e-300, 0.0, 0.0), (math.nan, 0.0, 0.0), (0.0, 0.0, math.inf)] + [vec(rng, 1e-12, 3.0) for _ in range(150)]
    for w in ws:
        m.row("frames::rotation_from_vector", "C", f(*w), f(*flat(FR.rotation_from_vector(w))))
    places = [(0.0, 0.0, 1.0), (123.4, -45.6, 7.8), (0.0, 90.0, 1.0), (180.0, -90.0, 2.0), (-0.0, -0.0, 0.0), (math.nan, 0.0, 1.0), (0.0, math.inf, 1.0)]
    places += [(rng.uniform(-720.0, 720.0), rng.uniform(-90.0, 90.0), 10.0 ** rng.uniform(-1.0, 2.0)) for _ in range(200)]
    for lon, lat, r in places:
        m.row("frames::to_cartesian", "C", f(lon, lat, r), f(*FR.to_cartesian(lon, lat, r)))
    vs = [(1.0, 0.0, 0.0), (0.0, 0.0, 0.0), (-0.0, -0.0, 0.0), (0.0, 0.0, -1.0), (-1.0, -0.0, 0.0), (1e-9, -1e-9, 1.0), (math.nan, 0.0, 0.0),
          (math.inf, 0.0, 0.0), (1e300, 1e300, 1e300)] + [vec(rng, 1e-3, 1e3) for _ in range(200)]
    for v in vs:
        m.row("frames::to_spherical", "C", f(*v), f(*FR.to_spherical(v)))
    m.row("frames::frame_bias_matrix", "C", ["n:"], f(*flat(FR.frame_bias_matrix())))
    m.row("frames::fk5_to_icrs_matrix", "C", ["n:"], f(*flat(FR.fk5_to_icrs_matrix())))
    jds = [2451545.0, JD_ERFA_BP06, 2415020.0, 2488070.0] + SPECIAL + [rng.uniform(2268923.5, 2634166.5) for _ in range(100)]
    jds += [rng.uniform(990557.5, 3912515.5) for _ in range(40)]
    for jd in jds:
        m.row("frames::precession_matrix", "C", f(jd), f(*flat(FR.precession_matrix(jd))))
        m.row("frames::icrs_to_mean_equator_matrix", "C", f(jd), f(*flat(FR.icrs_to_mean_equator_matrix(jd))))
        m.row("frames::icrs_to_mean_ecliptic_matrix", "C", f(jd), f(*flat(FR.icrs_to_mean_ecliptic_matrix(jd))))
        v = vec(rng, 0.1, 50.0)
        m.row("frames::icrs_to_ecliptic_of_date", "C", f(*v, jd), f(*FR.icrs_to_ecliptic_of_date(v, jd)))
    for e in [0.0, -0.0, 23.4392911, 90.0] + SPECIAL + [rng.uniform(22.0, 25.0) for _ in range(50)]:
        m.row("frames::equator_to_ecliptic_matrix", "C", f(e), f(*flat(FR.equator_to_ecliptic_matrix(e))))
    stars = [(101.287155, -16.716116), (math.degrees(1.76779433), math.degrees(-0.2917517103)), (0.0, 90.0), (0.0, -90.0), (359.9999999, 0.0),
             (math.nan, 0.0)] + [(rng.uniform(0.0, 360.0), rng.uniform(-90.0, 90.0)) for _ in range(200)]
    for ra, dec in stars:
        m.row("frames::fk5_to_icrs", "C", f(ra, dec), f(*FR.fk5_to_icrs(ra, dec)))
        m.row("frames::icrs_to_fk5", "C", f(ra, dec), f(*FR.icrs_to_fk5(ra, dec)))
    ecl = [(26.11428, 0.0, 2448976.5), (0.0, 0.0, 2451545.0), (359.99, -1.0, 2415020.0), (10.0, 89.0, 2451545.0), (math.nan, 0.0, 2451545.0),
           (0.0, 0.0, math.inf)]
    ecl += [(rng.uniform(-360.0, 720.0), rng.choice((rng.uniform(-8.0, 8.0), rng.uniform(-60.0, 60.0), 0.0)),
             rng.choice((rng.uniform(2268923.5, 2634166.5), rng.uniform(990557.5, 3912515.5)))) for _ in range(250)]
    for lon, lat, jd in ecl:
        m.row("frames::vsop87_to_fk5", "C", f(lon, lat, jd), f(*FR.vsop87_to_fk5(lon, lat, jd)))
        m.row("frames::vsop87d_to_iau2006", "C", f(lon, lat, jd), f(*FR.vsop87d_to_iau2006(lon, lat, jd)))
    return m
