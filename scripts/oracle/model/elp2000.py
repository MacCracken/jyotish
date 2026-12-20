"""elp2000/mod.rs: the Moon, from ELP/MPP02 fitted to LLR, with the amplitudes of A9."""
import functools

import theories as T

from .calendar import julian_centuries
from .coords import normalize_degrees, rad_to_deg
from .num import PI, sin_cos
from .nutation import precession_longitude
from .summing import Kahan

ARCSEC_PER_RAD, AU_KM = 648000.0 / PI, 149597870.7
KMAX = [8, 5, 6, 4, 12, 43, 42, 41, 8, 6, 3, 2, 2]


@functools.cache
def center():
    c, offset = [], 0
    for k in KMAX:
        c.append(offset + k)
        offset += 2 * k + 1
    return c, offset


@functools.cache
def tables():
    """{"V0": [((index, …), S, C)], …}: a factor (argument, multiple) is a place in Powers."""
    c, _ = center()
    for _, rows in T.port_elp()[2].items():
        for k, _, _ in rows:
            assert len(k) <= 6 and all(abs(m) <= KMAX[j] for j, m in k)
    return {n: [(tuple(c[j] + m for j, m in k), s, a) for k, s, a in rows] for n, rows in T.port_elp()[2].items()}


class Powers:
    def __init__(self, t):
        c, n = center()
        e = [(1.0, 0.0)] * n
        for j, p in enumerate(T.port_elp()[0]):
            arg = p[0] + t * (p[1] + t * (p[2] + t * (p[3] + t * p[4])))
            s, co = sin_cos(arg)
            re, im = 1.0, 0.0
            for k in range(1, KMAX[j] + 1):
                re, im = re * co - im * s, re * s + im * co
                e[c[j] + k] = re, im
                e[c[j] - k] = re, -im
        self.e = e

    def term(self, t):
        f, s, c = t
        re, im = self.e[f[0]]
        for i in f[1:]:
            a, b = self.e[i]
            re, im = re * a - im * b, re * b + im * a
        return s * im + c * re

    def sum(self, terms):
        acc = [Kahan() for _ in range(4)]
        whole = len(terms) // 4 * 4
        for i, t in enumerate(terms):
            acc[i % 4 if i < whole else 0].add(self.term(t))
        total = Kahan()
        for a in acc:
            total.add(a.sum())
        return total.sum()

    def series(self, name, t):
        p = [self.sum(tables()[f"{name}{k}"]) for k in range(4)]
        return p[0] + t * (p[1] + t * (p[2] + t * p[3]))


def longitude_of_date(v_arcsec, t):
    w = T.port_elp()[1]
    w1 = w[0] + t * (w[1] + t * (w[2] + t * (w[3] + t * w[4])))
    return normalize_degrees(rad_to_deg(v_arcsec / ARCSEC_PER_RAD + w1) + precession_longitude(t))


def lunar_longitude(jd):
    t = julian_centuries(jd)
    return longitude_of_date(Powers(t).series("V", t), t)


def lunar_latitude(jd):
    t = julian_centuries(jd)
    return Powers(t).series("U", t) / 3600.0


def lunar_distance_km(jd):
    t = julian_centuries(jd)
    return Powers(t).series("R", t) * T.port_elp()[3]


def lunar_distance_au(jd):
    return lunar_distance_km(jd) / AU_KM


def lunar_coordinates(jd):
    t = julian_centuries(jd)
    p = Powers(t)
    return longitude_of_date(p.series("V", t), t), p.series("U", t) / 3600.0, p.series("R", t) * T.port_elp()[3]
