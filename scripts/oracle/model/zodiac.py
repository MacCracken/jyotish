"""zodiac.rs: signs, and the Lahiri ayanamsa."""
import published as P

from .calendar import julian_centuries
from .coords import normalize_degrees
from .num import invalid, is_finite, shown, to_int
from .nutation import OTHER, nutation_longitude, precession_longitude

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
LAHIRI_T0_JD, _TRUE, _NUT = (float(x) for x in P.lahiri())
LAHIRI_MEAN_AT_T0 = _TRUE - _NUT


def tropical_sign(longitude_deg):
    if not is_finite(longitude_deg):
        raise invalid(f"longitude must be finite, got {shown(longitude_deg)}")
    return sign_of(longitude_deg)


def sign_of(longitude_deg):
    lon = normalize_degrees(longitude_deg)
    index = min(to_int(lon / 30.0, 0, 2 ** 64 - 1), 11)
    return SIGNS[index], lon - float(index) * 30.0


def sidereal_sign(longitude_deg, jd):
    return tropical_sign(tropical_to_sidereal(longitude_deg, jd))


def lahiri_ayanamsa(jd):
    t0, p = julian_centuries(LAHIRI_T0_JD), OTHER["p"]
    lieske = -((p[2] * t0 + p[1]) * t0 + p[0]) * t0 / 3600.0
    return LAHIRI_MEAN_AT_T0 + lieske + precession_longitude(julian_centuries(jd))


def lahiri_ayanamsa_true(jd):
    return lahiri_ayanamsa(jd) + nutation_longitude(jd)


def tropical_to_sidereal(longitude_deg, jd):
    return normalize_degrees(longitude_deg - lahiri_ayanamsa_true(jd))


def sidereal_to_tropical(longitude_deg, jd):
    return normalize_degrees(longitude_deg + lahiri_ayanamsa_true(jd))
