"""parallax.rs: the observer on WGS-84 (C3), and the Moon's topocentric place from vectors (F7)."""
from .coords import deg_to_rad, normalize_degrees, rad_to_deg
from .num import asin, atan, atan2, cos, hypot, sin, tan

EARTH_RADIUS_KM, POLAR_RATIO = 6378.137, 0.9966471893352525


def geocentric_params(latitude_deg, height_m):
    """(ρ sin φ′, ρ cos φ′)."""
    lat = deg_to_rad(latitude_deg)
    u = atan(POLAR_RATIO * tan(lat))
    height = height_m / 1000.0 / EARTH_RADIUS_KM
    return POLAR_RATIO * sin(u) + height * sin(lat), cos(u) + height * cos(lat)


def horizontal_parallax(distance_km):
    return rad_to_deg(asin(EARTH_RADIUS_KM / distance_km))


def horizontal_parallax_au(distance_au):
    return horizontal_parallax(distance_au * 149597870.7)


def topocentric_moon(geo_lon, geo_lat, distance_km, lst_deg, obliquity_deg, observer):
    """The Moon's equatorial vector less the observer's, in units of the Moon's distance, turned back to the ecliptic."""
    latitude_deg, _, height_m = observer
    rho_sin, rho_cos = geocentric_params(latitude_deg, height_m)
    sin_hp = EARTH_RADIUS_KM / distance_km
    eps, lst, lon, lat = deg_to_rad(obliquity_deg), deg_to_rad(lst_deg), deg_to_rad(geo_lon), deg_to_rad(geo_lat)
    sin_eps, cos_eps, cos_lat = sin(eps), cos(eps), cos(lat)
    # The observer's vector on the ecliptic; the Moon's is there already.
    ox, oy, oz = rho_cos * cos(lst), rho_cos * sin(lst), rho_sin
    x = cos_lat * cos(lon) - sin_hp * ox
    y = cos_lat * sin(lon) - sin_hp * (oy * cos_eps + oz * sin_eps)
    z = sin(lat) - sin_hp * (oz * cos_eps - oy * sin_eps)
    return normalize_degrees(rad_to_deg(atan2(y, x))), rad_to_deg(atan2(z, hypot(x, y)))


def parallax_in_altitude(apparent_alt_deg, horizontal_parallax_deg):
    return rad_to_deg(deg_to_rad(horizontal_parallax_deg) * cos(deg_to_rad(apparent_alt_deg)))


def correct_lunar_position(jd_tt, observer):
    from .calendar import local_sidereal_time_tt
    from .elp2000 import lunar_coordinates
    from .nutation import true_obliquity
    lon, lat, dist = lunar_coordinates(jd_tt)
    return topocentric_moon(lon, lat, dist, local_sidereal_time_tt(jd_tt, observer[1]), true_obliquity(jd_tt), observer)
