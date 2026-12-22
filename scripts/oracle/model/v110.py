"""1.1.0's own form of every function whose formula the port changes: model_check.py compares it with the Rust text, and truth_check.py --old measures it."""
import math

from . import aberration, elp2000, parallax, physical
from .apparent import aberrated_lon_lat
from .calendar import gmst_degrees, gregorian_to_jd, julian_centuries, local_sidereal_time_tt
from .coords import deg_to_rad, mean_obliquity, normalize_degrees, rad_to_deg
from .delta_t import delta_t_jd, historic_delta_t, long_term_parabola, observed_delta_t, predicted_delta_t, LONG_TERM_JOIN, OBSERVED
from .frames import to_cartesian, to_spherical, vsop87_to_fk5
from .num import (PI, abs_, acos, asin, atan, atan2, clamp, copysign, cos, fmod, invalid, math_error, shown, signum, sin, sin_cos, sqrt, tan, to_degrees,
                  to_radians)
from .nutation import precession_ecliptic, precession_longitude, true_obliquity
from .planetary import compute_position, earth_heliocentric, heliocentric, heliocentric_to_geocentric
from .summing import find_root
from .sun import mean_anomaly_meeus, mean_longitude_meeus, solar_distance_au, solar_latitude, solar_longitude
from .transit import daily_motion, half_turn

C_AU_DAY = 173.14463272
REFRACTION_CORRECTION, SUN_RISE_SET_ALTITUDE, MOON_RISE_SET_ALTITUDE = -0.5667, -0.8333, 0.125


def gmst_degrees_110(jd_ut1):
    t = julian_centuries(jd_ut1)
    return normalize_degrees(280.46061837 + 360.98564736629 * (jd_ut1 - 2451545.0) + (-1.0 / 38710000.0 * t + 0.000387933) * t * t)


def ecliptic_to_equatorial(lon_deg, lat_deg, obliquity_deg):
    lon, lat, eps = deg_to_rad(lon_deg), deg_to_rad(lat_deg), deg_to_rad(obliquity_deg)
    sin_lon, cos_lon, sin_lat, cos_lat, sin_eps, cos_eps = sin(lon), cos(lon), sin(lat), cos(lat), sin(eps), cos(eps)
    ra = atan2(sin_lon * cos_eps * cos_lat - sin_lat * sin_eps, cos_lon * cos_lat)
    return normalize_degrees(rad_to_deg(ra)), rad_to_deg(asin(clamp(sin_lat * cos_eps + cos_lat * sin_eps * sin_lon, -1.0, 1.0)))


def delta_t(year):
    if OBSERVED[0][0] <= year <= OBSERVED[-1][0]:
        return observed_delta_t(year)
    if OBSERVED[-1][0] < year < LONG_TERM_JOIN:
        return predicted_delta_t(year)
    return historic_delta_t(year) if year < OBSERVED[0][0] else long_term_parabola(year)


def precess_ecliptic_from_j2000(lon_deg, lat_deg, t):
    eta_deg, big_pi_deg = precession_ecliptic(t)
    p = precession_longitude(t)
    eta, big_pi, lon0, lat0 = to_radians(eta_deg), to_radians(big_pi_deg), to_radians(lon_deg), to_radians(lat_deg)
    sin_d, cos_d = sin_cos(big_pi - lon0)
    a = cos(eta) * cos(lat0) * sin_d - sin(eta) * sin(lat0)
    b = cos(lat0) * cos_d
    c = cos(eta) * sin(lat0) + sin(eta) * cos(lat0) * sin_d
    return normalize_degrees(p + big_pi_deg - to_degrees(atan2(a, b))), to_degrees(asin(clamp(c, -1.0, 1.0)))


def precession_equatorial_meeus(t):
    zeta = 0.6406161 * t + 0.0000839 * t * t + 0.0000050 * t * t * t
    z = 0.6406161 * t + 0.0003041 * t * t + 0.0000051 * t * t * t
    theta = 0.5567530 * t - 0.0001185 * t * t - 0.0000116 * t * t * t
    return zeta, z, theta


def vsop87d_to_iau2006(lon_deg, lat_deg, jd):
    lon, lat = vsop87_to_fk5(lon_deg, lat_deg, jd)
    t = julian_centuries(jd)
    dp = ((-0.00008564 * t + 0.0056952) * t + 0.300405) * t / 3600.0
    return normalize_degrees(lon - dp), lat


def light_time(distance_au):
    return distance_au / C_AU_DAY


def planet_aberrated(planet, jd):
    """The place at jd − τ stays on the equinox of jd − τ."""
    e_lon, e_lat, e_r = earth_heliocentric(jd)
    tau = lon = lat = dist = 0.0
    for _ in range(5):
        lon, lat, dist = heliocentric_to_geocentric(*heliocentric(planet, jd - tau), e_lon, e_lat, e_r)
        new_tau = light_time(dist)
        converged = abs_(new_tau - tau) < 1e-6
        tau = new_tau
        if converged:
            break
    earth, rho = to_cartesian(e_lon, e_lat, e_r), to_cartesian(lon, lat, dist)
    q = earth[0] + rho[0], earth[1] + rho[1], earth[2] + rho[2]
    lon, lat, _ = to_spherical(aberration.deflect_by_sun(unit(rho), unit(q), unit(earth), e_r))
    lon, lat = apply_aberration(lon, lat, normalize_degrees(e_lon + 180.0), mean_obliquity(julian_centuries(jd)))
    return lon, lat, dist


def unit(v):
    n = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return v[0] / n, v[1] / n, v[2] / n


def apply_aberration(geo_lon, geo_lat, sun_lon, obliquity):
    dlon, dlat = annual_aberration(sun_lon, geo_lon, geo_lat, obliquity)
    return normalize_degrees(geo_lon + dlon), geo_lat + dlat


def annual_aberration(sun_lon, obj_lon, obj_lat, obliquity, jd_tt=None):
    sun_r, lon_r, lat_r, _ = deg_to_rad(sun_lon), deg_to_rad(obj_lon), deg_to_rad(obj_lat), deg_to_rad(obliquity)
    kappa = aberration.ABERRATION_CONSTANT / 3600.0
    cos_lat = cos(lat_r)
    safe = copysign(1e-10, cos_lat) if abs_(cos_lat) < 1e-10 else cos_lat
    delta_lon = (-kappa * cos(sun_r - lon_r) / safe) + (kappa * 0.016708634 * cos(deg_to_rad(102.93735) - lon_r) / safe)
    return delta_lon, -kappa * sin(lat_r) * (sin(sun_r - lon_r) - 0.016708634 * sin(deg_to_rad(102.93735) - lon_r))


def equation_of_time(jd):
    t = julian_centuries(jd)
    l0, m = deg_to_rad(mean_longitude_meeus(t)), deg_to_rad(mean_anomaly_meeus(t))
    e = 0.016708634 - 0.000042037 * t
    eps = deg_to_rad(mean_obliquity(t))
    y = tan(eps / 2.0)
    y = y * y
    eot = (y * sin(2.0 * l0) - 2.0 * e * sin(m) + 4.0 * e * y * sin(m) * cos(2.0 * l0) - 0.5 * y * y * sin(4.0 * l0)
           - 1.25 * e * e * sin(2.0 * m))
    return rad_to_deg(eot) * 4.0


def geocentric_params(latitude_deg, height_m):
    lat = deg_to_rad(latitude_deg)
    u = atan(0.99664719 * tan(lat))
    height = height_m / 1000.0 / parallax.EARTH_RADIUS_KM
    return 0.99664719 * sin(u) + height * sin(lat), cos(u) + height * cos(lat)


def topocentric_moon(geo_lon, geo_lat, distance_km, lst_deg, obliquity_deg, observer):
    rho_sin, rho_cos = geocentric_params(observer[0], observer[2])
    hp = deg_to_rad(parallax.horizontal_parallax(distance_km))
    eps, lst, lon, lat = deg_to_rad(obliquity_deg), deg_to_rad(lst_deg), deg_to_rad(geo_lon), deg_to_rad(geo_lat)
    sin_hp, sin_lon, cos_lon, sin_lat, cos_lat, sin_eps, cos_eps = sin(hp), sin(lon), cos(lon), sin(lat), cos(lat), sin(eps), cos(eps)
    ra = atan2(sin_lon * cos_eps - sin_lat / cos_lat * sin_eps, cos_lon)
    dec = asin(sin_lat * cos_eps + cos_lat * sin_eps * sin_lon)
    h = lst - ra
    cos_dec, sin_dec = cos(dec), sin(dec)
    delta_ra = atan2(-rho_cos * sin_hp * sin(h), cos_dec - rho_cos * sin_hp * cos(h))
    dec_prime = atan2((sin_dec - rho_sin * sin_hp) * cos(delta_ra), cos_dec - rho_cos * sin_hp * cos(h))
    ra_prime = ra + delta_ra
    sin_ra_p, cos_ra_p, sin_dec_p, cos_dec_p = sin(ra_prime), cos(ra_prime), sin(dec_prime), cos(dec_prime)
    lon_prime = atan2(sin_ra_p * cos_eps + sin_dec_p / cos_dec_p * sin_eps, cos_ra_p)
    lat_prime = asin(sin_dec_p * cos_eps - cos_dec_p * sin_eps * sin_ra_p)
    return normalize_degrees(rad_to_deg(lon_prime)), rad_to_deg(lat_prime)


def correct_lunar_position(jd_tt, observer):
    lon, lat, dist = elp2000.lunar_coordinates(jd_tt)
    return topocentric_moon(lon, lat, dist, local_sidereal_time_tt(jd_tt, observer[1]), true_obliquity(jd_tt), observer)


def ascendant(lst_deg, lat_deg, obliquity_deg):
    lst, lat, eps = deg_to_rad(lst_deg), deg_to_rad(lat_deg), deg_to_rad(obliquity_deg)
    return normalize_degrees(rad_to_deg(atan2(cos(lst), -(sin(lst) * cos(eps) + tan(lat) * sin(eps)))))


def angular_separation(lon1, lon2):
    diff = normalize_degrees(lon1 - lon2)
    return 360.0 - diff if diff > 180.0 else diff


def apparent_diameter(planet, jd):
    diam_km = physical.equatorial_diameter_km(planet)
    if planet == "Moon":
        dist_km = elp2000.lunar_distance_km(jd)
        if dist_km <= 0.0:
            raise math_error("lunar distance is non-positive")
        return diam_km / dist_km * 206265.0
    if planet == "Sun":
        dist_au = solar_distance_au(jd)
        if dist_au <= 0.0:
            raise math_error("solar distance is non-positive")
        return diam_km / (dist_au * physical.AU_KM) * 206265.0
    dist_au = compute_position(planet, jd)[3]
    if dist_au <= 0.0:
        raise math_error(f"{planet} distance is non-positive")
    return diam_km / (dist_au * physical.AU_KM) * 206265.0


def phase_angle(planet, jd):
    if planet == "Sun":
        return 0.0
    if planet == "Moon":
        psi = deg_to_rad(elongation(planet, jd))
        big_r = solar_distance_au(jd) * physical.AU_KM
        return to_degrees(atan2(big_r * sin(psi), elp2000.lunar_distance_km(jd) - big_r * cos(psi)))
    big_r = solar_distance_au(jd)
    d = compute_position(planet, jd)[3]
    r = heliocentric(planet, jd)[2]
    return to_degrees(acos(clamp((r * r + d * d - big_r * big_r) / (2.0 * r * d), -1.0, 1.0)))


def elongation(planet, jd):
    if planet == "Sun":
        return 0.0
    sun_lon, sun_lat = solar_longitude(jd), solar_latitude(jd)
    lon, lat = elp2000.lunar_coordinates(jd)[:2] if planet == "Moon" else compute_position(planet, jd)[1:3]
    b, b0 = deg_to_rad(lat), deg_to_rad(sun_lat)
    cos_psi = sin(b) * sin(b0) + cos(b) * cos(b0) * cos(deg_to_rad(lon - sun_lon))
    return to_degrees(acos(clamp(cos_psi, -1.0, 1.0)))


def elongation_from_sun(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("elongation is not defined for Sun or Moon")
    sun_lon, sun_lat = aberrated_lon_lat("Sun", jd)
    lon, lat = aberrated_lon_lat(planet, jd)
    b, b0 = to_radians(lat), to_radians(sun_lat)
    dlon = normalize_degrees(lon - sun_lon)
    psi = to_degrees(acos(clamp(sin(b) * sin(b0) + cos(b) * cos(b0) * cos(to_radians(dlon)), -1.0, 1.0)))
    return -psi if dlon > 180.0 else psi


def placidus_cusp(ramc, fraction, above, lat, eps):
    sin_eps, cos_eps = sin_cos(eps)

    def lon_from_ra(ra):
        return atan2(sin(ra), cos(ra) * cos_eps)

    def target(ra):
        dec = asin(sin_eps * sin(lon_from_ra(ra)))
        dsa = PI / 2.0 + asin(clamp(tan(lat) * tan(dec), -1.0, 1.0))
        return ramc + fraction * dsa if above else ramc + PI - fraction * (PI - dsa)
    ra = ramc + fraction * PI / 2.0 if above else ramc + PI - fraction * PI / 2.0
    for _ in range(200):
        after = target(ra)
        if abs_(after - ra) < 1e-12:
            return normalize_degrees(rad_to_deg(lon_from_ra(after)))
        ra = after
    return None


def golden_section_max(a, b, f):
    gr = 0.618033988749895
    c, d = b - gr * (b - a), a + gr * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(60):
        if abs_(b - a) < 1e-6:
            break
        if fc < fd:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = f(d)
        else:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = f(c)
    return (a + b) / 2.0


def next_greatest_elongation(planet, jd):
    if planet not in ("Mercury", "Venus"):
        raise invalid(f"greatest elongation is only defined for inner planets, not {planet}")
    step = 1.0
    prev_abs = abs_(elongation_from_sun(planet, jd - step))
    curr_jd = jd
    curr_abs = abs_(elongation_from_sun(planet, curr_jd))
    for _ in range(500):
        next_jd = curr_jd + step
        next_abs = abs_(elongation_from_sun(planet, next_jd))
        if curr_abs > prev_abs and curr_abs > next_abs:
            peak = golden_section_max(curr_jd - step, curr_jd + step, lambda t: abs_(elongation_from_sun(planet, t)))
            if peak > jd:
                e = elongation_from_sun(planet, peak)
                return planet, "GreatestElongationEast" if e > 0.0 else "GreatestElongationWest", peak, e
        prev_abs, curr_abs, curr_jd = curr_abs, next_abs, next_jd
    raise invalid(f"greatest elongation search did not converge for {planet} within 500 days")


def next_station(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("Sun and Moon do not have stations")
    step = 5.0
    jd_a, motion_a = jd, daily_motion(planet, jd)
    for _ in range(500):
        jd_b = jd_a + step
        motion_b = daily_motion(planet, jd_b)
        if signum(motion_a) != signum(motion_b):
            at = find_root(lambda t: daily_motion(planet, t), jd_a, jd_b, motion_a, motion_b, 1e-6)
            return planet, "Station", at, elongation_from_sun(planet, at)
        jd_a, motion_a = jd_b, motion_b
    raise invalid(f"station search did not converge for {planet}")


def next_retrograde_station(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("Sun and Moon do not go retrograde")
    step, max_steps = 5.0, 200
    jd_a, motion_a = jd, daily_motion(planet, jd)
    if motion_a < 0.0:
        for _ in range(max_steps):
            jd_a += step
            motion_a = daily_motion(planet, jd_a)
            if motion_a > 0.0:
                break
    jd_b = jd_a
    for _ in range(max_steps):
        jd_b += step
        motion_b = daily_motion(planet, jd_b)
        if motion_b < 0.0:
            return find_root(lambda t: daily_motion(planet, t), jd_a, jd_b, motion_a, motion_b, 1e-6)
        jd_a, motion_a = jd_b, motion_b
    raise invalid("retrograde station search did not converge")


def equatorial_position(planet, jd):
    if planet == "Sun":
        lon, lat = solar_longitude(jd), 0.0
    elif planet == "Moon":
        lon, lat, _ = elp2000.lunar_coordinates(jd)
    else:
        _, lon, lat, *_ = compute_position(planet, jd)
    return ecliptic_to_equatorial(lon, lat, mean_obliquity(julian_centuries(jd)))


def interpolate(y1, y2, y3, n):
    a, b = y2 - y1, y3 - y2
    c = b - a
    return y2 + n * (a + b + n * c) / 2.0


def interpolate_angle(y1, y2, y3, n):
    a, b = half_turn(y2 - y1), half_turn(y3 - y2)
    c = b - a
    return normalize_degrees(y2 + n * (a + b + n * c) / 2.0)


class DayContext:
    def __init__(self, ra, dec, theta0, dt, lat, lon_deg, h0):
        self.ra, self.dec, self.theta0, self.delta_t, self.lat, self.lon_deg, self.h0 = ra, dec, theta0, dt, lat, lon_deg, h0

    def hour_angle_dec(self, m):
        n = m + self.delta_t
        ra = interpolate_angle(*self.ra, n)
        dec = interpolate(*self.dec, n)
        h = normalize_degrees(self.theta0 + 360.985647 * m + self.lon_deg - ra)
        return h - 360.0 if h > 180.0 else h, deg_to_rad(dec)

    def excess(self, m):
        h, dec = self.hour_angle_dec(m)
        alt = asin(clamp(sin(self.lat) * sin(dec) + cos(self.lat) * cos(dec) * cos(deg_to_rad(h)), -1.0, 1.0))
        return rad_to_deg(alt) - self.h0, h, dec

    def transit(self, m0):
        for start in (m0, m0 + 1.0, m0 - 1.0):
            m = start
            for _ in range(20):
                dm = -self.hour_angle_dec(m)[0] / 360.0
                m += dm
                if abs_(dm) < 1e-8:
                    if 0.0 <= m < 1.0:
                        return m
                    break
        return None

    def crossing(self, guess, rising):
        if guess is not None:
            m = guess
            for _ in range(20):
                f, h, dec = self.excess(m)
                denom = 360.0 * cos(dec) * cos(self.lat) * sin(deg_to_rad(h))
                if abs_(denom) < 1e-12:
                    break
                dm = f / denom
                m += dm
                if abs_(dm) < 1e-8:
                    f, h, _ = self.excess(m)
                    if 0.0 <= m < 1.0 and abs_(f) < 1e-6 and (h < 0.0 if rising else h > 0.0):
                        return m
                    break
        prev_m, prev_f = 0.0, self.excess(0.0)[0]
        for i in range(1, 145):
            m = float(i) / 144
            f = self.excess(m)[0]
            if (prev_f < 0.0 and f >= 0.0) if rising else (prev_f >= 0.0 and f < 0.0):
                lo, hi = prev_m, m
                while hi - lo > 1e-8:
                    mid = 0.5 * (lo + hi)
                    if (self.excess(mid)[0] < 0.0) == rising:
                        lo = mid
                    else:
                        hi = mid
                root = 0.5 * (lo + hi)
                if root < 1.0:
                    return root
            prev_m, prev_f = m, f
        return None


def normalize_m(m):
    r = fmod(m, 1.0)
    return r + 1.0 if r < 0.0 else r


def rise_set_transit(planet, year, month, day, lat_deg, lon_deg):
    if not -90.0 <= lat_deg <= 90.0 or not math.isfinite(lon_deg):
        raise invalid(f"observer position ({shown(lat_deg)}, {shown(lon_deg)}) out of range")
    jd0 = gregorian_to_jd(year, month, day, 0, 0, 0.0)
    ra1, dec1 = equatorial_position(planet, jd0 - 1.0)
    ra2, dec2 = equatorial_position(planet, jd0)
    ra3, dec3 = equatorial_position(planet, jd0 + 1.0)
    h0 = SUN_RISE_SET_ALTITUDE if planet == "Sun" else MOON_RISE_SET_ALTITUDE if planet == "Moon" else REFRACTION_CORRECTION
    ctx = DayContext((ra1, ra2, ra3), (dec1, dec2, dec3), gmst_degrees_110(jd0), delta_t_jd(jd0) / 86400.0, deg_to_rad(lat_deg), lon_deg, h0)
    m0 = normalize_m((ra2 - lon_deg - ctx.theta0) / 360.0)
    dec = deg_to_rad(dec2)
    low = cos(ctx.lat) * cos(dec)
    cos_h0 = (sin(deg_to_rad(ctx.h0)) - sin(ctx.lat) * sin(dec)) / low if low != 0.0 else math.inf
    h = rad_to_deg(acos(cos_h0)) / 360.0 if abs_(cos_h0) <= 1.0 else None
    transit = ctx.transit(m0)
    rise = ctx.crossing(None if h is None else normalize_m(m0 - h), True)
    down = ctx.crossing(None if h is None else normalize_m(m0 + h), False)
    return tuple(None if m is None else jd0 + m for m in (rise, transit, down))


__all__ = ["PI", "sqrt", "gmst_degrees"]


# ── orbital.rs (ADR 008): 1.1.0's μ☉ and its period in sidereal years ───────────────────────────────────────────────

MU_SUN_SI_110, AU_METRES_110 = 1.32712440018e20, 149597870700.0


def powf(x, y):
    """Rust's f64::powf: libm's pow."""
    return math.pow(x, y)


def orbital_period_days(semi_major_axis_au):
    """Kepler's third law with the Earth's sidereal year for its unit (A26)."""
    return 365.256363 * powf(semi_major_axis_au, 1.5)


def orbital_velocity_km_s(distance_au, semi_major_axis_au):
    """Vis-viva with 1.1.0's μ☉, DE405's (A25)."""
    r = distance_au * AU_METRES_110
    a = semi_major_axis_au * AU_METRES_110
    v_sq = MU_SUN_SI_110 * (2.0 / r - 1.0 / a)
    return sqrt(v_sq) / 1000.0


def heliocentric_state(planet, jd):
    """The state with 1.1.0's μ☉ (A25): its velocity is that μ's."""
    from . import orbital
    return orbital.heliocentric_state(planet, jd, MU_SUN_SI_110)
