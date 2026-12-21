"""aberration.rs: light time, the Sun's deflection, annual aberration with the orbit's terms in T (A7)."""
import published as P

from .calendar import julian_centuries
from .coords import deg_to_rad, normalize_degrees, rad_to_deg
from .num import abs_, atan2, copysign, cos, finite_at, max_, sin, sqrt

C_AU_DAY = 173.14463267424034                                            # c · 86400 / au, rounded once (F6)
SUN_SCHWARZSCHILD_AU = float(P.erfa_frames()["srs"])
SUN = {k: [float(x) for x in v] if isinstance(v, list) else float(v) for k, v in P.meeus_sun().items()}
ABERRATION_CONSTANT = SUN["kappa"]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def deflect_by_sun(p, q, e, em):
    dlim = 1e-6 / max_(em * em, 1.0)
    qpe = q[0] + e[0], q[1] + e[1], q[2] + e[2]
    w = SUN_SCHWARZSCHILD_AU / em / max_(dot(q, qpe), dlim)
    peq = cross(p, cross(e, q))
    return p[0] + w * peq[0], p[1] + w * peq[1], p[2] + w * peq[2]


def light_time(distance_au):
    return distance_au / C_AU_DAY


def geocentric_vector(p_lon, p_lat, p_r, e_lon, e_lat, e_r):
    p_lon_r, p_lat_r, e_lon_r, e_lat_r = deg_to_rad(p_lon), deg_to_rad(p_lat), deg_to_rad(e_lon), deg_to_rad(e_lat)
    x = p_r * cos(p_lat_r) * cos(p_lon_r) - e_r * cos(e_lat_r) * cos(e_lon_r)
    y = p_r * cos(p_lat_r) * sin(p_lon_r) - e_r * cos(e_lat_r) * sin(e_lon_r)
    z = p_r * sin(p_lat_r) - e_r * sin(e_lat_r)
    return x, y, z, sqrt(x * x + y * y + z * z)


def light_time_correction(jd, planet_at_jd, earth_at_jd):
    e = earth_at_jd(jd)
    p = planet_at_jd(jd)
    tau = light_time(geocentric_vector(*p, *e)[3])
    for _ in range(3):
        p = planet_at_jd(jd - tau)
        tau = light_time(geocentric_vector(*p, *e)[3])
    x, y, z, dist = geocentric_vector(*p, *e)
    return finite_at(jd, normalize_degrees(rad_to_deg(atan2(y, x))), rad_to_deg(atan2(z, sqrt(x * x + y * y))), dist, tau)


def annual_aberration(sun_lon, obj_lon, obj_lat, obliquity, jd_tt):
    """Meeus 23.2, e and the perihelion by 25.4 and ch. 23 at the date. `obliquity` is reserved, as in 1.1.0."""
    t = julian_centuries(jd_tt)
    sun_r, lon_r, lat_r = deg_to_rad(sun_lon), deg_to_rad(obj_lon), deg_to_rad(obj_lat)
    e = (SUN["e"][2] * t + SUN["e"][1]) * t + SUN["e"][0]
    peri = deg_to_rad((SUN["perihelion"][2] * t + SUN["perihelion"][1]) * t + SUN["perihelion"][0])
    kappa = ABERRATION_CONSTANT / 3600.0
    cos_lat = cos(lat_r)
    safe = copysign(1e-10, cos_lat) if abs_(cos_lat) < 1e-10 else cos_lat
    delta_lon = (-kappa * cos(sun_r - lon_r) / safe) + (kappa * e * cos(peri - lon_r) / safe)
    delta_lat = -kappa * sin(lat_r) * (sin(sun_r - lon_r) - e * sin(peri - lon_r))
    return delta_lon, delta_lat


def apply_aberration(geo_lon, geo_lat, sun_lon, obliquity, jd_tt):
    dlon, dlat = annual_aberration(sun_lon, geo_lon, geo_lat, obliquity, jd_tt)
    return normalize_degrees(geo_lon + dlon), geo_lat + dlat
