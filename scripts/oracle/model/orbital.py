"""orbital.rs: the bridge to falak (ADR 008). A planet's state on its mean Keplerian elements, by falak's solver and conversions, its geocentric
place from that, and an orbit's period and speed. falak works in metres and seconds; the bridge gives au and days, as 1.1.0 did.

1.1.0's own μ☉ (DE405's) and its period in sidereal years are gone: μ☉ is falak's, DE440's (A25), and the period is falak's 2π √(a³/μ☉) (A26).
"""
from . import falak as F
from .calendar import julian_centuries
from .coords import normalize_degrees, rad_to_deg
from .delta_t import tt_to_unix
from .num import NAN, JyotishError, atan2, finite_at, invalid, math_error, sqrt, to_radians
from .nutation import precess_ecliptic_from_j2000
from .planetary import EARTH_ELEMENTS, ELEMENTS

AU_METRES, MU_SUN = F.AU_METRES, F.MU_SUN


def _falak(fn, wrap, *args):
    """falak's call, its failure as 1.1.0 turned it: the kind, and falak's own text after `wrap`'s words."""
    try:
        return fn(*args)
    except F.FalakError as err:
        what, words = wrap
        raise what(f"{words}: {err.display()}") from None


def solve_kepler(mean_anomaly, eccentricity):
    return _falak(F.mean_to_true_anomaly, (math_error, "Kepler solver"), mean_anomaly, eccentricity)


def state_to_au(state):
    au_per_m = 1.0 / AU_METRES
    au_day_per_ms = 86400.0 / AU_METRES
    position, velocity = state
    return (position[0] * au_per_m, position[1] * au_per_m, position[2] * au_per_m), \
           (velocity[0] * au_day_per_ms, velocity[1] * au_day_per_ms, velocity[2] * au_day_per_ms)


def state_from_elements(me, t, mu=MU_SUN):
    (a0, a1), (e0, e1), (i0, i1), (l0, l1), (p0, p1), (n0, n1) = me
    a = a0 + a1 * t
    e = e0 + e1 * t
    i_deg = i0 + i1 * t
    node_deg = n0 + n1 * t
    peri_lon = p0 + p1 * t
    l = l0 + l1 * t                                                      # noqa: E741
    if i_deg < 0.0:                                                      # the barycentre's tiny negative inclination: the node turned 180°
        i_deg, node_deg = -i_deg, node_deg + 180.0
    i, node = to_radians(i_deg), to_radians(node_deg)
    arg_peri = to_radians(peri_lon - node_deg)
    mean_anomaly = to_radians(normalize_degrees(l - peri_lon))
    true_anom = _falak(F.mean_to_true_anomaly, (math_error, "Kepler solver"), mean_anomaly, e)
    elements = _falak(F.orbital_elements_new, (invalid, "orbital elements"), a * AU_METRES, e, i, node, arg_peri, true_anom)
    state = _falak(F.elements_to_state, (math_error, "state vector"), elements, mu)
    return state_to_au(state)


def heliocentric_state(planet, jd, mu=MU_SUN):
    """(position in au, velocity in au/day), on the ecliptic and equinox of J2000. `mu` is for v110 alone: 1.1.0's own μ☉ (A25)."""
    if planet not in ELEMENTS or planet == "EM Bary":
        raise invalid("use sun/moon modules for Sun/Moon positions")
    position, velocity = state_from_elements(ELEMENTS[planet], julian_centuries(jd), mu)
    six = finite_at(jd, *position, *velocity)
    return six[:3], six[3:]


def compute_position(planet, jd):
    t = julian_centuries(jd)
    planet_state = heliocentric_state(planet, jd)
    earth_state = state_from_elements(EARTH_ELEMENTS, t)
    x = planet_state[0][0] - earth_state[0][0]
    y = planet_state[0][1] - earth_state[0][1]
    z = planet_state[0][2] - earth_state[0][2]
    dist = sqrt(x * x + y * y + z * z)
    lon = normalize_degrees(rad_to_deg(atan2(y, x)))
    lat = rad_to_deg(atan2(z, sqrt(x * x + y * y)))
    lon, lat = precess_ecliptic_from_j2000(lon, lat, t)
    return finite_at(jd, planet, lon, lat, dist, tt_to_unix(jd))


def orbital_period_days(semi_major_axis_au):
    """2π √(a³/μ☉) in days (A26), or a NaN where falak has no period: an a that is not positive, or a period too long for an f64."""
    try:
        return F.orbital_period(semi_major_axis_au * AU_METRES, MU_SUN) / F.SECONDS_PER_DAY
    except F.FalakError:
        return NAN


def orbital_velocity_km_s(distance_au, semi_major_axis_au):
    """The vis-viva speed in km/s, or a NaN where falak has none."""
    try:
        return F.vis_viva(distance_au * AU_METRES, semi_major_axis_au * AU_METRES, MU_SUN) / 1000.0
    except F.FalakError:
        return NAN


__all__ = ["JyotishError"]
