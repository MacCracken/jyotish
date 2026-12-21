"""eclipse.rs: Meeus, chapter 54."""
import math

import published as P

from .coords import deg_to_rad
from .elp2000 import lunar_distance_km
from .num import abs_, cos, ephemeris_error, floor, invalid, max_, shown, sin, sqrt, total_key
from .sun import solar_distance_au

MAX_SEARCH_LUNATIONS, EARTH_RADIUS_KM = 50, 6378.14
SYNODIC_MONTH, LUNATION_EPOCH = 29.530588861, 2451550.09766


def mean_jde(k):
    """The JDE of the mean lunation `k`, chapter 49's (49.1)."""
    t = k / 1236.85
    t2, t3, t4 = t * t, t * t * t, t * t * t * t
    return LUNATION_EPOCH + SYNODIC_MONTH * k + 0.00015437 * t2 - 0.000000150 * t3 + 0.00000000073 * t4


def eccentricity(k):
    """Meeus's E, the eccentricity of the Earth's orbit beside that of 2000 (47.6)."""
    t = k / 1236.85
    return 1.0 - 0.002516 * t - 0.0000074 * (t * t)


def syzygy(k, solar):
    """(JDE, γ, u, the Moon's distance), or None where the node is too far."""
    t = k / 1236.85
    t2, t3, t4 = t * t, t * t * t, t * t * t * t
    f = deg_to_rad(160.7108 + 390.67050284 * k - 0.0016118 * t2 - 0.00000227 * t3 + 0.000000011 * t4)
    if abs_(sin(f)) > 0.36:
        return None
    m = deg_to_rad(2.5534 + 29.10535670 * k - 0.0000014 * t2 - 0.00000011 * t3)
    mp = deg_to_rad(201.5643 + 385.81693528 * k + 0.0107582 * t2 + 0.00001238 * t3 - 0.000000058 * t4)
    om = deg_to_rad(124.7746 - 1.56375588 * k + 0.0020672 * t2 + 0.00000215 * t3)
    e = eccentricity(k)
    f1 = f - deg_to_rad(0.02665) * sin(om)
    a1 = deg_to_rad(299.77 + 0.107408 * k - 0.009173 * t2)
    c_mp, c_m = (-0.4075, 0.1721) if solar else (-0.4065, 0.1727)
    jde = (mean_jde(k) + c_mp * sin(mp) + c_m * e * sin(m) + 0.0161 * sin(2.0 * mp) - 0.0097 * sin(2.0 * f1) + 0.0073 * e * sin(mp - m)
           - 0.0050 * e * sin(mp + m) - 0.0023 * sin(mp - 2.0 * f1) + 0.0021 * e * sin(2.0 * m) + 0.0012 * sin(mp + 2.0 * f1)
           + 0.0006 * e * sin(2.0 * mp + m) - 0.0004 * sin(3.0 * mp) - 0.0003 * e * sin(m + 2.0 * f1) + 0.0003 * sin(a1)
           - 0.0002 * e * sin(m - 2.0 * f1) - 0.0002 * e * sin(2.0 * mp - m) - 0.0002 * sin(om))
    p = (0.2070 * e * sin(m) + 0.0024 * e * sin(2.0 * m) - 0.0392 * sin(mp) + 0.0116 * sin(2.0 * mp) - 0.0073 * e * sin(mp + m)
         + 0.0067 * e * sin(mp - m) + 0.0118 * sin(2.0 * f1))
    q = (5.2207 - 0.0048 * e * cos(m) + 0.0020 * e * cos(2.0 * m) - 0.3299 * cos(mp) - 0.0060 * e * cos(mp + m)
         + 0.0041 * e * cos(mp - m))
    w = abs_(cos(f1))
    gamma = (p * cos(f1) + q * sin(f1)) * (1.0 - 0.0048 * w)
    u = 0.0059 + 0.0046 * e * cos(m) - 0.0182 * cos(mp) + 0.0004 * cos(2.0 * mp) - 0.0005 * cos(m + mp)
    return jde, gamma, u, lunar_distance_km(jde)


def first_k(jd, offset):
    """The lunation before the one `jd` is in, by the whole of (49.1): its month is not even, which makes six lunations 55,000 years ago. None where E is not
    positive, after the year 25,501 and before −55,502: an orbit has no such eccentricity, and γ goes by it (A24)."""
    k = (jd - LUNATION_EPOCH) / SYNODIC_MONTH
    for _ in range(2):
        k -= (mean_jde(k) - jd) / SYNODIC_MONTH
    return floor(k - offset) - 1.0 + offset if eccentricity(k) > 0.0 else None


def classify_solar(jde, gamma, u, moon_km):
    g = abs_(gamma)
    if g > 1.5433 + u:
        return None
    if g < 0.9972:
        kind = ("SolarTotal" if u < 0.0 else "SolarAnnular" if u > 0.0047 else "SolarHybrid" if u < 0.00464 * sqrt(1.0 - g * g) else "SolarAnnular")
        sun_sd = 959.63 / solar_distance_au(jde)
        near = moon_km - EARTH_RADIUS_KM * sqrt(max_(1.0 - g * g, 0.0))
        return kind, (358473400.0 / near) / sun_sd
    kind = "SolarPartial" if g >= 0.9972 + abs_(u) else "SolarTotal" if u < 0.0 else "SolarAnnular"
    return kind, (1.5433 + u - g) / (0.5461 + 2.0 * u)


def classify_lunar(jde, gamma, u, moon_km):
    g = abs_(gamma)
    penumbral, umbral = (1.5573 + u - g) / 0.5450, (1.0128 - u - g) / 0.5450
    if penumbral <= 0.0:
        return None
    return ("LunarTotal", umbral) if umbral >= 1.0 else ("LunarPartial", umbral) if umbral > 0.0 else ("LunarPenumbral", penumbral)


def next_eclipse(jd, solar):
    """(type, JD TT of the maximum, magnitude, γ)."""
    if not math.isfinite(jd):
        raise invalid(f"non-finite Julian Date {shown(jd)}")
    k = first_k(jd, 0.0 if solar else 0.5)
    if k is None:
        raise ephemeris_error(f"JD {shown(jd)} is too far off for Meeus's eclipses")
    for _ in range(MAX_SEARCH_LUNATIONS + 2):
        s = syzygy(k, solar)
        got = s and (classify_solar if solar else classify_lunar)(*s)
        if got and s[0] > jd:
            return got[0], s[0], got[1], s[1]
        k += 1.0
    raise ephemeris_error(f"no {'solar' if solar else 'lunar'} eclipse found within {MAX_SEARCH_LUNATIONS} lunations")


def eclipses_in_year(year):
    from .calendar import gregorian_to_jd
    start, end = gregorian_to_jd(year, 1, 1, 0, 0, 0.0), gregorian_to_jd(year + 1, 1, 1, 0, 0, 0.0)
    out = []
    for solar in (True, False):
        at = start
        while True:
            e = next_eclipse(at, solar)
            if not e[1] < end:
                break
            at = e[1] + 20.0
            out.append(e)
    return sorted(out, key=lambda e: total_key(e[1]))


__all__ = ["P"]
