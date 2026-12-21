"""parallax.rs: the observer on WGS-84 (C3), and the Moon's topocentric place from vectors (F7)."""
from .coords import deg_to_rad, mean_obliquity, normalize_degrees, rad_to_deg
from .num import asin, atan, atan2, cos, finite_at, hypot, invalid, is_finite, math_error, shown, sin, tan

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
    if not distance_km > 0.0:
        raise invalid(f"the Moon's distance must be positive, got {shown(distance_km)} km")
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
    got = normalize_degrees(rad_to_deg(atan2(y, x))), rad_to_deg(atan2(z, hypot(x, y)))
    if not (is_finite(got[0]) and is_finite(got[1])):
        raise math_error("no finite topocentric place")
    return got


def parallax_in_altitude(apparent_alt_deg, horizontal_parallax_deg):
    return rad_to_deg(deg_to_rad(horizontal_parallax_deg) * cos(deg_to_rad(apparent_alt_deg)))


def correct_lunar_position(jd_tt, observer):
    """All on the true equinox, and Δψ taken off at the end: 1.1.0 has the mean equinox and sidereal time with the true obliquity (A17)."""
    from .calendar import julian_centuries, local_sidereal_time_tt
    from .elp2000 import lunar_coordinates
    from .nutation import nutation_components
    lon, lat, dist = finite_at(jd_tt, *lunar_coordinates(jd_tt))
    dpsi, deps = nutation_components(jd_tt)
    dpsi, eps = dpsi / 3600.0, mean_obliquity(julian_centuries(jd_tt)) + deps / 3600.0
    lst = local_sidereal_time_tt(jd_tt, observer[1]) + dpsi * cos(deg_to_rad(eps))
    seen = topocentric_moon(lon + dpsi, lat, dist, lst, eps, observer)
    return normalize_degrees(seen[0] - dpsi), seen[1]
