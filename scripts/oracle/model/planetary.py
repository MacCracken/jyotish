"""planetary.rs: geocentric places, and the mean Keplerian elements of the meeus tier."""
import published as P

from . import top2013, vsop87
from .calendar import julian_centuries
from .coords import deg_to_rad, normalize_degrees, rad_to_deg
from .delta_t import tt_to_unix
from .frames import vsop87d_to_iau2006
from .num import abs_, asin, atan2, cos, finite_at, hypot, invalid, sin, sqrt
from .nutation import precess_ecliptic_from_j2000, precess_ecliptic_to_j2000

PLANETS = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")
_T1 = {**P.jpl_table1(), "Pluto": P.jpl_table1_pluto()}
ELEMENTS = {k: [tuple(map(float, x)) for x in v] for k, v in _T1.items()}
EARTH_ELEMENTS = ELEMENTS["EM Bary"]


def heliocentric_to_geocentric(h_lon, h_lat, h_r, e_lon, e_lat, e_r):
    h_lon, h_lat, e_lon, e_lat = deg_to_rad(h_lon), deg_to_rad(h_lat), deg_to_rad(e_lon), deg_to_rad(e_lat)
    x = h_r * cos(h_lat) * cos(h_lon) - e_r * cos(e_lat) * cos(e_lon)
    y = h_r * cos(h_lat) * sin(h_lon) - e_r * cos(e_lat) * sin(e_lon)
    z = h_r * sin(h_lat) - e_r * sin(e_lat)
    return normalize_degrees(rad_to_deg(atan2(y, x))), rad_to_deg(atan2(z, sqrt(x * x + y * y))), sqrt(x * x + y * y + z * z)


def kepler_heliocentric_j2000(el, t):
    a, e, i, l, peri, node = (x0 + x1 * t for x0, x1 in el)  # noqa: E741
    i, node, peri = deg_to_rad(i), deg_to_rad(node), deg_to_rad(peri)
    m = deg_to_rad(normalize_degrees(l - rad_to_deg(peri)))
    ea = solve_kepler(m, e)
    v = 2.0 * atan2(sqrt(1.0 + e) * sin(ea / 2.0), sqrt(1.0 - e) * cos(ea / 2.0))
    r = a * (1.0 - e * cos(ea))
    arg = v + peri - node
    lon = atan2(sin(arg) * cos(i), cos(arg)) + node
    lat = asin(sin(arg) * sin(i))
    return normalize_degrees(rad_to_deg(lon)), rad_to_deg(lat), r


def heliocentric(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("use sun/moon module for Sun/Moon positions")
    if planet in ("Mercury", "Venus", "Mars"):
        lon, lat, r = vsop87.planet_heliocentric(planet, jd)
        return (*vsop87d_to_iau2006(lon, lat, jd), r)
    return top2013.planet_heliocentric(planet, jd)


def heliocentric_on(planet, jd, jd_equinox):
    """The place at jd on the mean ecliptic and equinox of jd_equinox: light left the planet at the first and arrives at the second (A12)."""
    if planet in top2013.NUMBER:
        return top2013.planet_heliocentric_on(planet, jd, jd_equinox)
    lon, lat, r = heliocentric(planet, jd)
    lon, lat = precess_ecliptic_to_j2000(lon, lat, julian_centuries(jd))
    return (*precess_ecliptic_from_j2000(lon, lat, julian_centuries(jd_equinox)), r)


def earth_heliocentric(jd):
    lon, lat, r = vsop87.earth_heliocentric(jd)
    return (*vsop87d_to_iau2006(lon, lat, jd), r)


def solve_kepler(m, e):
    ea = m + e * sin(m)
    for _ in range(50):
        denom = 1.0 - e * cos(ea)
        if abs_(denom) < 1e-15:
            break
        delta = (ea - e * sin(ea) - m) / denom
        ea -= delta
        if abs_(delta) < 1e-12:
            return ea
    return ea


def compute_position(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("use sun/moon module for Sun/Moon positions")
    e = earth_heliocentric(jd)
    return finite_at(jd, planet, *heliocentric_to_geocentric(*heliocentric(planet, jd), *e), tt_to_unix(jd))


def compute_all_positions(jd):
    return [compute_position(p, jd) for p in PLANETS]


def compute_position_meeus(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("use sun/moon module for Sun/Moon positions")
    t = julian_centuries(jd)
    lon, lat, dist = heliocentric_to_geocentric(*kepler_heliocentric_j2000(ELEMENTS[planet], t), *kepler_heliocentric_j2000(EARTH_ELEMENTS, t))
    return finite_at(jd, planet, *precess_ecliptic_from_j2000(lon, lat, t), dist, tt_to_unix(jd))


__all__ = ["hypot"]
