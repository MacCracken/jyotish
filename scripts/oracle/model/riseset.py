"""riseset.rs: rise, transit and set, from apparent places every six hours of the day itself (A2, A5)."""
from .apparent import aberrated
from .calendar import GMST, gmst_degrees, gregorian_to_jd, julian_centuries
from .coords import deg_to_rad, ecliptic_to_equatorial, mean_obliquity, normalize_degrees, rad_to_deg
from .delta_t import delta_t_jd
from .num import abs_, acos, asin, clamp, cos, fmod, invalid, shown, sin
from .nutation import nutation_components
from .parallax import horizontal_parallax_au
from .summing import comes_back, find_root
from .transit import half_turn

REFRACTION, SUN_LIMB, MOON_FACTOR = -34.0 / 60.0, -50.0 / 60.0, 0.7275
NEWTON_ITERS, M_TOL, SCAN_STEPS, NODES = 20, 1e-8, 144, 4
SLOPE_STEP = 0.0009765625                                                  # a day / 1024


def standard_altitude(planet, distance_au):
    """The geocentric altitude of the centre when the upper limb stands on the refracted horizon, degrees (Meeus, ch. 15)."""
    hp = horizontal_parallax_au(distance_au)
    return MOON_FACTOR * hp + REFRACTION if planet == "Moon" else hp + SUN_LIMB if planet == "Sun" else hp + REFRACTION


def equatorial_place(planet, jd_tt):
    """(right ascension less the equation of the equinoxes, declination, standard altitude), degrees: for the mean sidereal time."""
    lon, lat, dist = aberrated(planet, jd_tt)
    dpsi, deps = nutation_components(jd_tt)
    eps = mean_obliquity(julian_centuries(jd_tt)) + deps / 3600.0
    ra, dec = ecliptic_to_equatorial(lon + dpsi / 3600.0, lat, eps)
    return ra - dpsi / 3600.0 * cos(deg_to_rad(eps)), dec, standard_altitude(planet, dist)


def normalize_m(m):
    r = fmod(m, 1.0)
    return r + 1.0 if r < 0.0 else r


def differences(y):
    """Newton's forward differences of five values."""
    out, row = [y[0]], list(y)
    while len(row) > 1:
        row = [b - a for a, b in zip(row, row[1:])]
        out.append(row[0])
    return out


def interpolate(d, m):
    s = m * float(NODES)
    return d[0] + s * (d[1] + (s - 1.0) / 2.0 * (d[2] + (s - 2.0) / 3.0 * (d[3] + (s - 3.0) / 4.0 * d[4])))


class Day:
    def __init__(self, planet, jd0, lat_deg, lon_deg):
        dt = delta_t_jd(jd0) / 86400.0
        at = [equatorial_place(planet, jd0 + (float(k) / float(NODES) + dt)) for k in range(NODES + 1)]
        ra = [at[0][0]]
        for p in at[1:]:
            ra.append(ra[-1] + half_turn(p[0] - normalize_degrees(ra[-1])))
        self.ra, self.dec, self.h0 = differences(ra), differences([p[1] for p in at]), differences([p[2] for p in at])
        self.theta0, self.lat, self.lon_deg = gmst_degrees(jd0), deg_to_rad(lat_deg), lon_deg
        self.sin_lat, self.cos_lat = sin(self.lat), cos(self.lat)

    def hour_angle_dec(self, m):
        theta = self.theta0 + GMST[1] * m
        h = normalize_degrees(theta + self.lon_deg - interpolate(self.ra, m))
        return h - 360.0 if h > 180.0 else h, deg_to_rad(interpolate(self.dec, m))

    def excess(self, m):
        h, dec = self.hour_angle_dec(m)
        alt = asin(clamp(self.sin_lat * sin(dec) + self.cos_lat * cos(dec) * cos(deg_to_rad(h)), -1.0, 1.0))
        return rad_to_deg(alt) - interpolate(self.h0, m), h, dec

    def transit(self, m0):
        for start in (m0, m0 + 1.0, m0 - 1.0):
            m = start
            for _ in range(NEWTON_ITERS):
                dm = -self.hour_angle_dec(m)[0] / 360.0
                m += dm
                if abs_(dm) < M_TOL:
                    if 0.0 <= m < 1.0:
                        return m
                    break
        return None

    def slope(self, m):
        """How much higher the body is some 84 s after `m` than as long before it."""
        return self.excess(m + SLOPE_STEP)[0] - self.excess(m - SLOPE_STEP)[0]

    def turning_point(self, a, b):
        """Where the altitude turns between a and b, or None where it goes one way at both."""
        at_a, at_b = self.slope(a), self.slope(b)
        return None if (at_a < 0.0) == (at_b < 0.0) else find_root(self.slope, a, b, at_a, at_b, M_TOL)

    def crossing(self, guess, rising):
        if guess is not None:
            m = guess
            for _ in range(NEWTON_ITERS):
                f, h, dec = self.excess(m)
                denom = 360.0 * cos(dec) * self.cos_lat * sin(deg_to_rad(h))
                if abs_(denom) < 1e-12:
                    break
                dm = f / denom
                m += dm
                if abs_(dm) < M_TOL:
                    f, h, _ = self.excess(m)
                    if 0.0 <= m < 1.0 and abs_(f) < 1e-6 and (h < 0.0 if rising else h > 0.0):
                        return m
                    break
        before_m, prev_m = -1.0 / float(SCAN_STEPS), 0.0
        before_f, prev_f = self.excess(before_m)[0], self.excess(prev_m)[0]
        for i in range(1, SCAN_STEPS + 2):
            m = float(i) / float(SCAN_STEPS)
            f = self.excess(m)[0]
            ends = None
            if comes_back(before_f, prev_f, f):                           # up over the horizon and down again within a step or two, or the other way (A23)
                top = self.turning_point(before_m, m)
                if top is not None and (self.excess(top)[0] < 0.0) != (prev_f < 0.0):
                    ends = (before_m, top) if (prev_f < 0.0) == rising else (top, m)
            elif (prev_f < 0.0 and f >= 0.0) if rising else (prev_f >= 0.0 and f < 0.0):
                ends = prev_m, m
            if ends:
                lo, hi = ends
                while hi - lo > M_TOL:
                    mid = 0.5 * (lo + hi)
                    if (self.excess(mid)[0] < 0.0) == rising:
                        lo = mid
                    else:
                        hi = mid
                root = 0.5 * (lo + hi)
                if 0.0 <= root < 1.0:
                    return root
            before_m, before_f, prev_m, prev_f = prev_m, prev_f, m, f
        return None


def rise_set_transit(planet, year, month, day, lat_deg, lon_deg):
    """(rise, transit, set) as Julian dates in UT, None for an event that is not on the day."""
    import math
    if not -90.0 <= lat_deg <= 90.0 or not math.isfinite(lon_deg):
        raise invalid(f"observer position ({shown(lat_deg)}, {shown(lon_deg)}) out of range")
    jd0 = gregorian_to_jd(year, month, day, 0, 0, 0.0)
    d = Day(planet, jd0, lat_deg, lon_deg)
    m0 = normalize_m((d.ra[0] - lon_deg - d.theta0) / 360.0)
    dec = deg_to_rad(d.dec[0])
    cos_h0 = (sin(deg_to_rad(d.h0[0])) - d.sin_lat * sin(dec)) / (d.cos_lat * cos(dec)) if d.cos_lat * cos(dec) != 0.0 else math.inf
    h = rad_to_deg(acos(cos_h0)) / 360.0 if abs_(cos_h0) <= 1.0 else None
    transit = d.transit(m0)
    rise = d.crossing(None if h is None else normalize_m(m0 - h), True)
    down = d.crossing(None if h is None else normalize_m(m0 + h), False)
    return tuple(None if m is None else jd0 + m for m in (rise, transit, down))
