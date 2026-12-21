"""apparent.rs: light time, deflection, aberration and nutation together."""
from . import elp2000
from .aberration import SUN, apply_aberration, deflect_by_sun, light_time
from .calendar import julian_centuries
from .coords import mean_obliquity, normalize_degrees
from .delta_t import tt_to_unix
from .frames import to_cartesian, to_spherical
from .num import abs_, finite_at, invalid, sqrt
from .nutation import nutation_longitude
from .planetary import compute_position, earth_heliocentric, heliocentric_on, heliocentric_to_geocentric

LIGHT_TIME_TOL = 1e-9                                                     # days: the place returned is the one at the light time before the last (A13)
MEAN_TAU, MEAN_MOTION, AU_KM = 384400.0 / 299792.458 / 86400.0, 13.176358, 149597870.7


def unit(v):
    n = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return v[0] / n, v[1] / n, v[2] / n


def planet_aberrated(planet, jd):
    e_lon, e_lat, e_r = earth_heliocentric(jd)
    tau = lon = lat = dist = 0.0
    for _ in range(6):
        lon, lat, dist = heliocentric_to_geocentric(*heliocentric_on(planet, jd - tau, jd), e_lon, e_lat, e_r)
        new = light_time(dist)
        done = abs_(new - tau) < LIGHT_TIME_TOL
        tau = new
        if done:
            break
    earth, rho = to_cartesian(e_lon, e_lat, e_r), to_cartesian(lon, lat, dist)
    q = earth[0] + rho[0], earth[1] + rho[1], earth[2] + rho[2]
    lon, lat, _ = to_spherical(deflect_by_sun(unit(rho), unit(q), unit(earth), e_r))
    sun_lon = normalize_degrees(e_lon + 180.0)
    lon, lat = apply_aberration(lon, lat, sun_lon, mean_obliquity(julian_centuries(jd)), jd)
    return lon, lat, dist


def sun_aberrated(jd):
    e_lon, e_lat, r = earth_heliocentric(jd)
    return normalize_degrees(e_lon + 180.0 + SUN["aberration"] / (3600.0 * r)), -e_lat, r


def moon_light_time_corrected(jd):
    lon, lat, dist_km = elp2000.lunar_coordinates(jd - MEAN_TAU)
    dist = dist_km / AU_KM
    tau = light_time(dist)
    return normalize_degrees(lon + MEAN_MOTION * (MEAN_TAU - tau)), lat, dist


def aberrated(planet, jd):
    return sun_aberrated(jd) if planet == "Sun" else moon_light_time_corrected(jd) if planet == "Moon" else planet_aberrated(planet, jd)


def _apparent(planet, jd):
    lon, lat, dist = aberrated(planet, jd)
    return finite_at(jd, planet, normalize_degrees(lon + nutation_longitude(jd)), lat, dist, tt_to_unix(jd))


def apparent_position(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("use apparent_sun() or apparent_moon() for Sun/Moon")
    return _apparent(planet, jd)


def apparent_sun(jd):
    return _apparent("Sun", jd)


def apparent_moon(jd):
    return _apparent("Moon", jd)


def aberrated_lon_lat(planet, jd):
    return aberrated(planet, jd)[:2]


def apparent_lon_lat(planet, jd):
    lon, lat = aberrated_lon_lat(planet, jd)
    return normalize_degrees(lon + nutation_longitude(jd)), lat


def apparent_longitude(planet, jd):
    return apparent_lon_lat(planet, jd)[0]


def geometric_position(planet, jd):
    from .moon import lunar_position
    from .sun import solar_position
    return solar_position(jd) if planet == "Sun" else lunar_position(jd) if planet == "Moon" else compute_position(planet, jd)
