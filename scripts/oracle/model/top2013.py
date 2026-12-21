"""top2013/mod.rs: Jupiter to Pluto, from TOP2013."""
import functools
import math

import published as P
import theories as T

from .calendar import J2000_0, julian_centuries
from .coords import mean_obliquity
from .frames import equator_to_ecliptic_matrix, frame_bias_matrix, mat_mul, mat_vec, to_spherical
from .num import TAU, atan2, ephemeris_error, fmod, hypot, invalid, rem_euclid, shown, sin, sin_cos, sqrt, to_radians
from .summing import Kahan

MAX_POWER, DAYS_PER_MILLENNIUM = 12, 365250.0
NUMBER = {name.capitalize(): n for n, name in T.TOP.items()}
MU = (float(T.top2013_freq()[5]) - float(T.top2013_freq()[6])) / 880.0
ROTATION = [float(x) for x in P.top2013_rotation()]                     # 23°26′21.41136″, −0.05188″


def cmul(a, b):
    return a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]


class ExpTable:
    """(cos kθ, sin kθ) for k < 2¹⁹, as a product of three table entries."""

    def __init__(self, theta):
        self.d0, self.d1 = self.powers(theta), self.powers(256.0 * theta)
        s, c = sin_cos(65536.0 * theta)
        self.d2 = [(1.0, 0.0)] * 8
        for j in range(1, 8):
            self.d2[j] = cmul(self.d2[j - 1], (c, s))

    @staticmethod
    def powers(phi):
        out = [(1.0, 0.0)] * 256
        s, c = sin_cos(phi)
        for j in range(1, 16):
            out[j] = cmul(out[j - 1], (c, s))
        s, c = sin_cos(16.0 * phi)
        for j in range(16, 256):
            out[j] = cmul(out[j - 16], (c, s))
        return out

    def get(self, k):
        return cmul(cmul(self.d0[k & 255], self.d1[(k >> 8) & 255]), self.d2[(k >> 16) & 7])


def evaluate(planet, t):
    freq, args = T.port_top(NUMBER[planet])
    table = ExpTable(MU * t)
    total, comp = [0.0] * (6 * (MAX_POWER + 1)), [0.0] * (6 * (MAX_POWER + 1))
    for k, terms in args:
        c, s = table.get(k)
        for slot, a, b in terms:
            # Kahan.add, written out
            y = (a * c + b * s) - comp[slot]
            new = total[slot] + y
            comp[slot] = (new - total[slot]) - y
            total[slot] = new
    el = []
    for v in range(6):
        acc, t_pow = Kahan(), 1.0
        for x in total[v * (MAX_POWER + 1):(v + 1) * (MAX_POWER + 1)]:
            acc.add(x * t_pow)
            t_pow *= t
        el.append(acc.sum())
    el[1] = rem_euclid(el[1] + freq * t, TAU)
    return el


def ellxyz(el):
    a, l, k, h, q, p = el  # noqa: E741
    fi = sqrt(1.0 - k * k - h * h)
    ki = sqrt(1.0 - q * q - p * p)
    u = 1.0 / (1.0 + fi)
    ex = hypot(k, h)
    ex2, ex3 = ex * ex, ex * ex * ex
    gl = fmod(l, TAU)
    gm = gl - atan2(h, k)
    e = gl + (ex - 0.125 * ex3) * sin(gm) + 0.5 * ex2 * sin(2.0 * gm) + 0.375 * ex3 * sin(3.0 * gm)
    iterations = 0
    while True:
        sin_e, cos_e = sin_cos(e)
        z3_re = k * cos_e + h * sin_e
        z3_im = k * sin_e - h * cos_e
        dl = gl - e + z3_im
        rsa = 1.0 - z3_re
        e += dl / rsa
        iterations += 1
        if abs(dl) < 1e-15 or iterations == 20:
            break
    xcw = (-k + cos_e + u * h * z3_im) / rsa
    xsw = (-h + sin_e - u * k * z3_im) / rsa
    xm = p * xcw - q * xsw
    xr = a * rsa
    return xr * (xcw - 2.0 * p * xm), xr * (xsw + 2.0 * q * xm), -2.0 * xr * ki * xm


def top2013_to_icrs_matrix():
    eps = to_radians(ROTATION[0] + ROTATION[1] / 60.0 + ROTATION[2] / 3600.0)
    phi = to_radians(ROTATION[3] / 3600.0)
    se, ce = sin_cos(eps)
    sp, cp = sin_cos(phi)
    return (cp, -sp * ce, sp * se), (sp, cp * ce, -cp * se), (0.0, se, ce)


@functools.cache
def to_j2000_ecliptic():
    return mat_mul(mat_mul(equator_to_ecliptic_matrix(mean_obliquity(0.0)), frame_bias_matrix()), top2013_to_icrs_matrix())


def millennia(jd):
    if math.isfinite(jd):
        return (jd - J2000_0) / DAYS_PER_MILLENNIUM
    raise invalid(f"TOP2013: Julian date must be finite, got {shown(jd)}")


def elliptic_elements(planet, jd):
    t = millennia(jd)
    if planet not in NUMBER:
        raise invalid(f"{planet} is not covered by TOP2013 (Jupiter–Pluto only)")
    el = evaluate(planet, t)
    if not (el[2] * el[2] + el[3] * el[3] < 1.0 and all(map(math.isfinite, el))):
        raise ephemeris_error(f"TOP2013 has no orbit for {planet} at JD {shown(jd)}")
    return el


def rectangular_top2013(planet, jd):
    return ellxyz(elliptic_elements(planet, jd))


def planet_heliocentric_j2000(planet, jd):
    return to_spherical(mat_vec(to_j2000_ecliptic(), rectangular_top2013(planet, jd)))


def planet_heliocentric_icrs(planet, jd):
    return mat_vec(top2013_to_icrs_matrix(), rectangular_top2013(planet, jd))


def planet_heliocentric(planet, jd):
    return planet_heliocentric_on(planet, jd, jd)


def planet_heliocentric_on(planet, jd, jd_equinox):
    """The place at jd on the mean ecliptic and equinox of jd_equinox (A12)."""
    from .nutation import precess_ecliptic_from_j2000
    lon, lat, r = planet_heliocentric_j2000(planet, jd)
    return (*precess_ecliptic_from_j2000(lon, lat, julian_centuries(jd_equinox)), r)
