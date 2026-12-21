"""sun.rs: the Sun's geometric place, the equation of time, Meeus's low-accuracy Sun."""
import published as P

from . import vsop87
from .aberration import SUN
from .calendar import julian_centuries
from .coords import deg_to_rad, mean_obliquity, normalize_degrees, rad_to_deg
from .delta_t import tt_to_unix
from .frames import vsop87d_to_iau2006
from .num import cos, finite_at, sin, tan

C = SUN["C"]


def solar_longitude(jd):
    return normalize_degrees(vsop87d_to_iau2006(vsop87.earth_longitude(jd), 0.0, jd)[0] + 180.0)


def solar_distance_au(jd):
    return vsop87.earth_radius(jd)


def solar_latitude(jd):
    return -vsop87d_to_iau2006(vsop87.earth_longitude(jd), vsop87.earth_latitude(jd), jd)[1]


def solar_position(jd):
    from .planetary import earth_heliocentric
    e_lon, e_lat, r = earth_heliocentric(jd)
    return finite_at(jd, "Sun", normalize_degrees(e_lon + 180.0), -e_lat, r, tt_to_unix(jd))


def eccentricity(t):
    """Meeus 25.4."""
    return (SUN["e"][2] * t + SUN["e"][1]) * t + SUN["e"][0]


def equation_of_time(jd):
    t = julian_centuries(jd)
    l0, m = deg_to_rad(mean_longitude_meeus(t)), deg_to_rad(mean_anomaly_meeus(t))
    e = eccentricity(t)
    eps = deg_to_rad(mean_obliquity(t))
    y = tan(eps / 2.0)
    y = y * y
    eot = (y * sin(2.0 * l0) - 2.0 * e * sin(m) + 4.0 * e * y * sin(m) * cos(2.0 * l0) - 0.5 * y * y * sin(4.0 * l0)
           - 1.25 * e * e * sin(2.0 * m))
    return rad_to_deg(eot) * 4.0


def mean_longitude_meeus(t):
    c = SUN["L0"]
    return normalize_degrees((c[2] * t + c[1]) * t + c[0])


def mean_anomaly_meeus(t):
    c = SUN["M"]
    return normalize_degrees((c[2] * t + c[1]) * t + c[0])


def equation_of_center_meeus(t, m_deg):
    m = deg_to_rad(m_deg)
    return ((C[2] * t + C[1]) * t + C[0]) * sin(m) + (-C[4] * t + C[3]) * sin(2.0 * m) + C[6] * sin(3.0 * m)


def solar_longitude_meeus(jd):
    t = julian_centuries(jd)
    l0, m = mean_longitude_meeus(t), mean_anomaly_meeus(t)
    sun_lon = l0 + equation_of_center_meeus(t, m)
    omega = SUN["node"][0] + SUN["node"][1] * t
    return normalize_degrees(sun_lon + (-SUN["apparent"][0] - SUN["apparent"][1] * sin(deg_to_rad(omega))))


def solar_distance_au_meeus(jd):
    t = julian_centuries(jd)
    m = mean_anomaly_meeus(t)
    e = eccentricity(t)
    v = deg_to_rad(m) + deg_to_rad(equation_of_center_meeus(t, m))
    return SUN["a"] * (1.0 - e * e) / (1.0 + e * cos(v))


__all__ = ["P"]
