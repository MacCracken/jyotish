"""star.rs: the navigational stars, their places from Hipparcos (A3)."""
import functools

import constants as K

from .calendar import J2000_0
from .coords import deg_to_rad, normalize_degrees
from .num import abs_, clamp, cos, total_key


@functools.cache
def catalogue():
    """[(name, Bayer letter, ra, dec, proper motion in ra·cos δ, in dec, magnitude)], as constants.py makes it."""
    return K.port_stars()


def position_at(star, jd):
    _, _, ra0, dec0, pm_ra, pm_dec, _ = star
    years = (jd - J2000_0) / 365.25
    cos_dec = cos(deg_to_rad(dec0))
    ra = ra0 + pm_ra * years / 3600.0 / cos_dec if abs_(cos_dec) > 1e-12 else ra0
    return normalize_degrees(ra), clamp(dec0 + pm_dec * years / 3600.0, -90.0, 90.0)


def _lower(s):
    """to_ascii_lowercase."""
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def find_star(name):
    return next((s for s in catalogue() if _lower(s[0]) == _lower(name)), None)


def brightest_stars(n):
    return sorted(catalogue(), key=lambda s: total_key(s[6]))[:n]
