"""physical.rs: diameters as 2 asin(R/d) (F4), phase angle and elongation by atan2 (F1, F2)."""
import published as P

from .coords import deg_to_rad
from .elp2000 import lunar_coordinates, lunar_distance_km
from .frames import to_cartesian
from .num import abs_, asin, atan2, cos, finite_at, hypot, math_error, sin, sqrt, to_degrees
from .planetary import compute_position, earth_heliocentric, heliocentric
from .sun import solar_distance_au, solar_latitude, solar_longitude

AU_KM, ARCSEC_PER_RAD = 149597870.7, 206264.80624709636
NAIF = {"Sun": 10, "Moon": 301, "Mercury": 199, "Venus": 299, "Mars": 499, "Jupiter": 599, "Saturn": 699, "Uranus": 799, "Neptune": 899, "Pluto": 999}
RADII = {b: float(P.wgccre2015()[n]) for b, n in NAIF.items()}


def equatorial_diameter_km(planet):
    return 2.0 * RADII[planet]


def apparent_diameter(planet, jd):
    if planet == "Moon":
        km, name = lunar_distance_km(jd), "lunar distance"
    elif planet == "Sun":
        au, name = solar_distance_au(jd), "solar distance"
        km = au * AU_KM
    else:
        au, name = compute_position(planet, jd)[3], f"{planet} distance"
        km = au * AU_KM
    if km <= 0.0:
        raise math_error(f"{name} is non-positive")
    return finite_at(jd, 2.0 * asin(0.5 * equatorial_diameter_km(planet) / km) * ARCSEC_PER_RAD)


def separation(lon1, lat1, lon2, lat2):
    """The angle in radians between two directions given in degrees, by atan2 of the cross and the dot product."""
    b1, b2, d = deg_to_rad(lat1), deg_to_rad(lat2), deg_to_rad(lon1 - lon2)
    s1, c1, s2, c2, cd = sin(b1), cos(b1), sin(b2), cos(b2), cos(d)
    return atan2(hypot(c1 * sin(d), c2 * s1 - s2 * c1 * cd), s1 * s2 + c1 * c2 * cd)


def elongation(planet, jd):
    if planet == "Sun":
        return 0.0
    sun_lon, sun_lat = solar_longitude(jd), solar_latitude(jd)
    lon, lat = lunar_coordinates(jd)[:2] if planet == "Moon" else compute_position(planet, jd)[1:3]
    return finite_at(jd, to_degrees(separation(lon, lat, sun_lon, sun_lat)))


def phase_angle(planet, jd):
    if planet == "Sun":
        return 0.0
    if planet == "Moon":
        psi = deg_to_rad(elongation(planet, jd))
        big_r = solar_distance_au(jd) * AU_KM
        return finite_at(jd, to_degrees(atan2(big_r * sin(psi), lunar_distance_km(jd) - big_r * cos(psi))))
    # The angle at the planet between the Sun and the Earth: of h and h − e, whose cross product is that of e and h.
    h, e = to_cartesian(*heliocentric(planet, jd)), to_cartesian(*earth_heliocentric(jd))
    cx, cy, cz = e[1] * h[2] - e[2] * h[1], e[2] * h[0] - e[0] * h[2], e[0] * h[1] - e[1] * h[0]
    dot = h[0] * (h[0] - e[0]) + h[1] * (h[1] - e[1]) + h[2] * (h[2] - e[2])
    return finite_at(jd, to_degrees(atan2(sqrt(cx * cx + cy * cy + cz * cz), dot)))


def illuminated_fraction(planet, jd):
    return (1.0 + cos(deg_to_rad(phase_angle(planet, jd)))) / 2.0


__all__ = ["abs_"]
