"""coords.rs: angles, the mean obliquity, ecliptic to equatorial."""
import constants as K
import published as P

from .num import PI, TAU, atan2, cos, hypot, rem_euclid, sin

OBL = [float(x) for x in P.erfa_obl06()]


def deg_to_rad(deg):
    return deg * PI / 180.0


def rad_to_deg(rad):
    return rad * 180.0 / PI


def normalize_degrees(deg):
    if 0.0 <= deg < 360.0:
        return deg
    r = rem_euclid(deg, 360.0)
    return 0.0 if r >= 360.0 else r


def normalize_radians(rad):
    if 0.0 <= rad < 2.0 * PI:
        return rad
    r = rem_euclid(rad, 2.0 * PI)
    return 0.0 if r >= 2.0 * PI else r


def mean_obliquity(t):
    c = OBL
    return (((((c[5] * t + c[4]) * t + c[3]) * t + c[2]) * t + c[1]) * t + c[0]) / 3600.0


def ecliptic_to_equatorial(lon_deg, lat_deg, obliquity_deg):
    """The declination by atan2 (F3): asin loses half the digits at the pole."""
    lon, lat, eps = deg_to_rad(lon_deg), deg_to_rad(lat_deg), deg_to_rad(obliquity_deg)
    sin_lon, cos_lon, sin_lat, cos_lat, sin_eps, cos_eps = sin(lon), cos(lon), sin(lat), cos(lat), sin(eps), cos(eps)
    x = cos_lon * cos_lat
    y = sin_lon * cos_eps * cos_lat - sin_lat * sin_eps
    z = sin_lat * cos_eps + cos_lat * sin_eps * sin_lon
    return normalize_degrees(rad_to_deg(atan2(y, x))), rad_to_deg(atan2(z, hypot(x, y)))


__all__ = ["K", "TAU", "deg_to_rad", "rad_to_deg", "normalize_degrees", "normalize_radians", "mean_obliquity", "ecliptic_to_equatorial"]
