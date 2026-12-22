"""What the truth gate runs: for each function of jyotish, its arguments, the model's call and the truth's (ADR 003).

A case's arguments are flat: floats are inputs whose half-ulp moves make the input spread; ints, bools and strings are not moved. `kinds` has one
letter an output: r a real; vvv a vector; a an angle in radians and g one in degrees, both modulo a turn; pp a direction, longitude and
latitude in degrees, measured on the sphere, since its pole is a convention; s a state that must be equal. A leading * repeats what follows.
`prepare` runs once a row on the unmoved arguments and gives the truth what must not change with them: a branch, or a start beside a root.
`tol` is the tolerance a search documents, in each output's unit, beside K: an event's time is right to within it.
"""
import math
from fractions import Fraction as Q
from typing import Callable, NamedTuple

from model import (aberration, apparent, aspect, calendar, coords, delta_t, eclipse, elp2000, event, frames, house, moon, nutation, orbital, parallax, phase, phenomena,
                   physical, planetary, refraction, riseset, spk, star, summing, sun, top2013, transit, v110, vsop87, zodiac)
from model.num import JyotishError

from . import formulas as X
from . import real as TR
from . import searches as Z
from . import sky as S

PI, PLANETS, OUTER, INNER = math.pi, planetary.PLANETS, ("Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"), ("Mercury", "Venus", "Mars")
BODIES = ("Sun", "Moon", *PLANETS)


class Case(NamedTuple):
    name: str                       # module.function
    sample: Callable                # rng → arguments
    model: Callable                 # the port's formula
    truth: Callable
    kinds: str
    cost: int = 1                   # how much dearer a row is than the usual one
    prepare: Callable = None
    edges: tuple = ()
    old: Callable = None            # 1.1.0's formula, where the port's differs
    tol: tuple = ()


# ── arguments ───────────────────────────────────────────────────────────────────────────────────────────────────────

def lg(r, lo, hi):
    return math.exp(r.uniform(math.log(lo), math.log(hi)))


def sgn(r):
    return r.choice((-1.0, 1.0))


def jd(r):
    """1500–2500 for the most part; the rest over ±4,000 years, which the theories' documentation reaches; some at 0h."""
    return r.choice((r.uniform(2268923.5, 2634166.5), r.uniform(2415020.5, 2488070.5), float(r.randrange(2400000, 2500000)) + 0.5, r.uniform(990557.5, 3912515.5)))


def near_now(r):
    return r.uniform(2268923.5, 2634166.5)


def cent(r):
    return r.choice((r.uniform(-5.0, 5.0), r.uniform(-1.0, 1.0), r.uniform(-40.0, 40.0), sgn(r) * lg(r, 1e-9, 1e-2), 0.0))


def lon(r):
    return r.choice((r.uniform(0.0, 360.0), r.uniform(0.0, 360.0), r.uniform(-720.0, 720.0), 90.0 * r.randrange(4) + sgn(r) * lg(r, 1e-12, 0.1), 90.0 * r.randrange(5)))


def lat(r):
    return r.choice((r.uniform(-90.0, 90.0), r.uniform(-8.0, 8.0), sgn(r) * (90.0 - lg(r, 1e-10, 0.1)), sgn(r) * lg(r, 1e-9, 0.1), 0.0, sgn(r) * 90.0))


def low_lat(r):
    return r.choice((r.uniform(-8.0, 8.0), r.uniform(-60.0, 60.0), 0.0))


def eps(r):
    return r.choice((r.uniform(22.0, 25.0), r.uniform(22.0, 25.0), 23.4392911))


def dist(r):
    return lg(r, 0.25, 50.0)


def direction(r):
    z, t = r.uniform(-1.0, 1.0), r.uniform(0.0, 2 * PI)
    s = math.sqrt(1.0 - z * z)
    return s * math.cos(t), s * math.sin(t), z


def vec(r, lo, hi):
    k = lg(r, lo, hi)
    return tuple(k * c for c in direction(r))


def flat(rows):
    return [x for row in rows for x in row]


def angle(r):
    return r.choice((r.uniform(-PI, PI), sgn(r) * lg(r, 1e-12, 0.1), r.uniform(-50.0, 50.0), 0.0))


def mat(a):
    return [a[0:3], a[3:6], a[6:9]]


def rotation(r):
    """A rotation's nine elements as binary64 has them."""
    return tuple(flat(frames.mat_mul(frames.mat_mul(frames.r3(angle(r)), frames.r1(angle(r))), frames.r3(angle(r)))))


def observer(r):
    return r.choice((r.uniform(-90.0, 90.0), r.uniform(-90.0, 90.0), sgn(r) * 90.0, 0.0, sgn(r) * lg(r, 1e-9, 1.0))), r.uniform(-180.0, 180.0), r.choice((0.0, r.uniform(-400.0, 9000.0)))


def moon_args(r):
    latitude, longitude, height = observer(r)
    return lon(r), r.choice((r.uniform(-5.3, 5.3), r.uniform(-5.3, 5.3), lat(r))), r.uniform(356000.0, 407000.0), lon(r), eps(r), latitude, longitude, height


def of(*samplers):
    return lambda r: tuple(s(r) for s in samplers)


def start(body):
    """The light time of the model's distance: beside the solution, which the truth then contracts to."""
    return lambda t, *_: apparent.aberrated(body, t)[2] / aberration.C_AU_DAY


def orbit_at(*c):
    """A heliocentric place that moves evenly: (λ, β, r) at J2000.0 and their rates, for both the model's and the truth's arithmetic."""
    return lambda t: (c[0] + c[1] * (t - 2451545.0), c[2] + c[3] * (t - 2451545.0), c[4] + c[5] * (t - 2451545.0))


def orbits(r):
    """A planet and the Earth, each at the rate Kepler's third law gives its distance."""
    out = [r.uniform(2400000.5, 2500000.5)]
    for a in (lg(r, 0.3, 40.0), r.uniform(0.98, 1.02)):
        out += [r.uniform(0.0, 360.0), 0.9856 / a ** 1.5, r.uniform(-7.0, 7.0), r.uniform(-1e-6, 1e-6), a, r.uniform(-1e-7, 1e-7) * a]
    return tuple(out)


CASES = []


def case(name, sample, model, truth, kinds, **kw):
    CASES.append(Case(name, sample, model, truth, kinds, **kw))


# ── num, coords, calendar, ΔT ───────────────────────────────────────────────────────────────────────────────────────

def _kahan(*xs):
    k = summing.Kahan()
    for x in xs:
        k.add(x)
    return k.sum()


case("num.kahan_sum", lambda r: tuple(sgn(r) * lg(r, 1e-8, 1e4) for _ in range(40)), _kahan, lambda *xs: sum(xs[1:], TR.Real(xs[0])), "r")
case("coords.deg_to_rad", of(lon), coords.deg_to_rad, lambda x: x * S.deg(), "r")
case("coords.rad_to_deg", of(angle), coords.rad_to_deg, lambda x: x / S.deg(), "r")
case("coords.normalize_degrees", lambda r: (r.choice((lon(r), sgn(r) * lg(r, 1e-20, 1e9))),), coords.normalize_degrees, lambda x: TR.mod(TR.Real(x), TR.Real(360)), "g")
case("coords.normalize_radians", lambda r: (r.choice((angle(r), sgn(r) * lg(r, 1e-20, 1e5))),), coords.normalize_radians,
     lambda x: TR.Real(x) - 2 * PI * TR.floor(TR.Real(x) / (2 * PI)), "a")
case("coords.mean_obliquity", of(cent), coords.mean_obliquity, lambda t: S.obliquity(TR.Real(t)) / S.deg(), "r")
case("coords.ecliptic_to_equatorial", of(lon, lat, eps), coords.ecliptic_to_equatorial, X.to_equator, "pp", old=v110.ecliptic_to_equatorial,
     edges=((270.0, 66.56 - 1e-7, 23.44), (90.0, 66.56 - 1e-7, 23.44)))
case("calendar.julian_centuries", of(jd), calendar.julian_centuries, S.cent, "r")
case("calendar.gregorian_to_jd", lambda r: (r.randrange(-4700, 9999), r.randrange(1, 13), r.randrange(1, 29), r.randrange(24), r.randrange(60), r.uniform(0.0, 60.0)),
     calendar.gregorian_to_jd, X.gregorian_to_jd, "r")
def by_the_minute(r):
    """A date a fraction of a second from a whole minute or hour, where the division of the day shows."""
    return float(r.randrange(2300000, 2600000)) - 0.5 + (60.0 * r.choice((r.randrange(1, 1440), 60 * r.randrange(1, 24))) + sgn(r) * lg(r, 3e-4, 0.03)) / 86400.0


case("calendar.jd_to_gregorian", lambda r: (r.choice((jd, by_the_minute))(r),), lambda t: (lambda g: (g[:5], g[5]))(calendar.jd_to_gregorian(t)), X.jd_to_gregorian, "sr",
     edges=tuple((2451544.5 + (3600.0 * h + 60.0 * m + 0.001) / 86400.0,) for h, m in ((5, 59), (14, 58), (23, 59))))
case("calendar.jd_to_unix", lambda r: (r.choice((jd(r), calendar.unix_to_jd(r.randrange(-10 ** 10, 10 ** 10)))),), calendar.jd_to_unix, X.jd_to_unix, "s")
case("calendar.unix_to_jd", lambda r: (r.randrange(-10 ** 11, 10 ** 11),), calendar.unix_to_jd, lambda n: TR.Real(n) / 86400 + calendar.JD_UNIX_EPOCH, "r")
case("calendar.gmst_degrees", of(jd), calendar.gmst_degrees, S.gmst, "g", old=v110.gmst_degrees_110)
case("calendar.gmst_hours", of(jd), calendar.gmst_hours, lambda t: TR.mod(S.gmst(t), TR.Real(360)) / 15, "h")
case("calendar.local_sidereal_time", of(jd, lon), calendar.local_sidereal_time, lambda t, x: S.gmst(t) + x, "g")
case("calendar.local_sidereal_time_tt", of(jd, lon), calendar.local_sidereal_time_tt, lambda t, x: S.gmst(TR.held(X.tt_to_ut1(t))) + x, "g")
SPANS = [(-2000, -500), *((a, b) for a, b, *_ in X.nasa() if b < 1955), (1941, 1955), (1955, 2026), (2027, 2150), (2150, 4000)]
case("delta_t.delta_t", lambda r: (r.uniform(*r.choice(SPANS)),), delta_t.delta_t, X.delta_t, "r", old=v110.delta_t)
for _span in SPANS:
    case(f"delta_t.delta_t({_span[0]} to {_span[1]})", lambda r, s=_span: (r.uniform(*s),), delta_t.delta_t, X.delta_t, "r")
case("delta_t.ut1_to_tt", of(jd), delta_t.ut1_to_tt, lambda t: t + X.delta_t(X.decimal_year(t)) / 86400, "r")
case("delta_t.tt_to_ut1", of(jd), delta_t.tt_to_ut1, X.tt_to_ut1, "r")

# ── nutation, precession, frames ────────────────────────────────────────────────────────────────────────────────────
case("nutation.nutation_components", of(jd), nutation.nutation_components, lambda t: S.nutation_b(S.cent(t), hold=True), "rr", cost=10)
case("nutation.nutation_components_2000a", of(jd), nutation.nutation_components_2000a, lambda t: S.nutation_a(S.cent(t), hold=True), "rr", cost=80)
case("nutation.nutation_components_2006a", of(jd), nutation.nutation_components_2006a, lambda t: S.nutation_a(S.cent(t), True, True), "rr", cost=80)
case("nutation.true_obliquity", of(jd), nutation.true_obliquity, lambda t: X.true_obliquity(S.cent(t)) / S.deg(), "r", cost=3)
case("nutation.true_obliquity_2006a", of(jd), nutation.true_obliquity_2006a, lambda t: (S.obliquity(S.cent(t)) + S.nutation_a(S.cent(t), True)[1] * S.arcsec()) / S.deg(), "r", cost=40)
case("nutation.nutation_longitude", of(jd), nutation.nutation_longitude, lambda t: S.nutation_b(S.cent(t), hold=True)[0] / 3600, "r", cost=10)
case("nutation.frame_bias", lambda r: (), nutation.frame_bias, X.frame_bias, "rrr", tol=(1e-12, 5e-7, 1e-12))
case("nutation.precession_longitude", of(cent), nutation.precession_longitude, lambda t: S.general_precession(TR.Real(t)) / S.deg(), "r")
case("nutation.precession_equatorial", of(cent), nutation.precession_equatorial, X.precession_equatorial, "rrr")
case("nutation.precession_ecliptic", of(cent), nutation.precession_ecliptic, X.precession_ecliptic, "rr")
case("nutation.precess_ecliptic_from_j2000", of(lon, lat, cent), nutation.precess_ecliptic_from_j2000, X.precess_from_j2000, "pp", old=v110.precess_ecliptic_from_j2000)
case("nutation.precess_ecliptic_to_j2000", of(lon, lat, cent), nutation.precess_ecliptic_to_j2000, X.precess_to_j2000, "pp")
case("nutation.precess_longitude", of(lon, jd), nutation.precess_longitude, lambda x, t: x + S.general_precession(S.cent(t)) / S.deg(), "g")
case("nutation.deprecess_longitude", of(lon, jd), nutation.deprecess_longitude, lambda x, t: x - S.general_precession(S.cent(t)) / S.deg(), "g")
case("nutation.annual_precession_rate", of(jd), nutation.annual_precession_rate, X.annual_precession_rate, "r")
case("nutation.precession_longitude_meeus", of(cent), nutation.precession_longitude_meeus, lambda t: X.meeus_angle("m_p", t), "r")
case("nutation.precession_equatorial_meeus", of(cent), nutation.precession_equatorial_meeus, lambda t: [X.meeus_angle(n, t) for n in ("m_zeta", "m_z", "m_theta")], "rrr",
     old=v110.precession_equatorial_meeus)
case("frames.mat_mul", lambda r: (*rotation(r), *rotation(r)), lambda *a: flat(frames.mat_mul(mat(a[:9]), mat(a[9:]))), lambda *a: flat(S.mul(mat(a[:9]), mat(a[9:]))), "vvv" * 3)
case("frames.mat_vec", lambda r: (*rotation(r), *vec(r, 1e-3, 1e3)), lambda *a: frames.mat_vec(mat(a[:9]), a[9:]), lambda *a: S.turn(mat(a[:9]), a[9:]), "vvv")
for _axis, _fn in enumerate((frames.r1, frames.r2, frames.r3)):
    case(f"frames.r{_axis + 1}", of(angle), lambda x, f=_fn: flat(f(x)), lambda x, k=_axis: flat(S.rot(k, TR.Real(x))), "vvv" * 3)
case("frames.rotation_from_vector", lambda r: vec(r, 1e-12, 3.0), lambda *w: flat(frames.rotation_from_vector(w)), lambda *w: flat(S.rodrigues([TR.Real(x) for x in w])), "vvv" * 3)
case("frames.to_cartesian", of(lon, lat, dist), frames.to_cartesian, X.cartesian, "vvv")
case("frames.to_spherical", lambda r: r.choice((vec(r, 1e-3, 1e3), tuple(x * k for x, k in zip(vec(r, 1.0, 10.0), (1e-9, 1e-9, 1.0))))), lambda *v: frames.to_spherical(v), X.spherical, "ppr")
case("frames.frame_bias_matrix", lambda r: (), lambda: flat(frames.frame_bias_matrix()), lambda: flat(S.frame_bias()), "vvv" * 3)
case("frames.precession_matrix", of(jd), lambda t: flat(frames.precession_matrix(t)), lambda t: flat(S.equator_of_date(S.cent(t))), "vvv" * 3)
case("frames.icrs_to_mean_ecliptic_matrix", of(jd), lambda t: flat(frames.icrs_to_mean_ecliptic_matrix(t)), lambda t: flat(S.icrs_to_ecliptic(S.cent(t))), "vvv" * 3)
case("frames.icrs_to_ecliptic_of_date", lambda r: (*vec(r, 0.1, 50.0), jd(r)), lambda x, y, z, t: frames.icrs_to_ecliptic_of_date((x, y, z), t),
     lambda x, y, z, t: X.spherical(*S.turn(S.icrs_to_ecliptic(S.cent(t)), (x, y, z))), "ppr")
case("frames.fk5_to_icrs", of(lon, lat), frames.fk5_to_icrs, lambda a, d: X.spherical(*S.turn(S.fk5(), X.cartesian(a, d, 1)))[:2], "pp")
case("frames.icrs_to_fk5", of(lon, lat), frames.icrs_to_fk5, lambda a, d: X.spherical(*S.turn(S.back(S.fk5()), X.cartesian(a, d, 1)))[:2], "pp")
case("frames.vsop87_to_fk5", of(lon, low_lat, jd), frames.vsop87_to_fk5, lambda x, b, t: X.degrees(*S.to_fk5(x * S.deg(), b * S.deg(), S.cent(t))), "pp")
case("frames.vsop87d_to_iau2006", of(lon, low_lat, jd), frames.vsop87d_to_iau2006, lambda x, b, t: X.degrees(*S.to_iau2006(x * S.deg(), b * S.deg(), S.cent(t))), "pp",
     old=v110.vsop87d_to_iau2006)

# ── the theories ─────────────────────────────────────────────────────────────────────────────────────────────────────
for _b in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"):
    case(f"vsop87.planet_heliocentric({_b})", of(jd), lambda t, b=_b: vsop87.planet_heliocentric(b, t), lambda t, b=_b: X.degrees(*S.vsop(b, S.cent(t))), "ppr", cost=14)
case("vsop87.earth_heliocentric", of(jd), vsop87.earth_heliocentric, lambda t: X.degrees(*S.vsop("Earth", S.cent(t))), "grr", cost=6)
for _b in OUTER:
    case(f"top2013.elliptic_elements({_b})", of(jd), lambda t, b=_b: top2013.elliptic_elements(b, t), lambda t, b=_b: S.top_elements(b, S.cent(t)), "rarrrr", cost=40)
    case(f"top2013.planet_heliocentric_icrs({_b})", of(jd), lambda t, b=_b: top2013.planet_heliocentric_icrs(b, t), lambda t, b=_b: S.top_icrs(b, S.cent(t)), "vvv", cost=40)
    case(f"top2013.planet_heliocentric({_b})", of(jd), lambda t, b=_b: top2013.planet_heliocentric(b, t), lambda t, b=_b: X.spherical(*S.planet(b, S.cent(t))), "ppr", cost=40)
case("top2013.planet_heliocentric_j2000(Saturn)", of(jd), lambda t: top2013.planet_heliocentric_j2000("Saturn", t), lambda t: X.spherical(*S.planet("Saturn", S.cent(t), TR.Real(0))), "ppr",
     cost=40)
case("elp2000.lunar_longitude", of(jd), lambda t: (elp2000.lunar_longitude(t), elp2000.lunar_latitude(t), elp2000.lunar_distance_au(t)),
     lambda t: (lambda a: X.degrees(a[0], a[1], a[2] / S.AU_KM))(S.elp(S.cent(t))), "grr", cost=40)
case("elp2000.lunar_coordinates", of(jd), elp2000.lunar_coordinates, lambda t: X.degrees(*S.elp(S.cent(t))), "grr", cost=40)

# ── positions ────────────────────────────────────────────────────────────────────────────────────────────────────────
case("aberration.light_time", of(dist), aberration.light_time, lambda d: d / TR.Real(S.LIGHT), "r", old=v110.light_time)
case("aberration.deflect_by_sun", lambda r: X.deflection_args(r, direction, lg), lambda *a: aberration.deflect_by_sun(a[:3], a[3:6], a[6:9], a[9]),
     lambda *a: S.deflection(a[:3], a[3:6], a[6:9], TR.Real(a[9])), "vvv")
case("aberration.annual_aberration", of(lon, low_lat, low_lat, eps, jd), aberration.annual_aberration, X.annual_aberration, "rr", old=v110.annual_aberration)
case("aberration.apply_aberration", of(lon, low_lat, lon, eps, jd), aberration.apply_aberration, X.apply_aberration, "pp")
case("aberration.light_time_correction", orbits, lambda t, *c: aberration.light_time_correction(t, orbit_at(*c[:6]), orbit_at(*c[6:])),
     lambda t, *c: X.light_time_correction(t, orbit_at(*c[:6]), orbit_at(*c[6:])), "pprr")
case("planetary.heliocentric_to_geocentric", of(lon, low_lat, dist, lon, low_lat, dist), planetary.heliocentric_to_geocentric, X.geocentric, "ppr")
case("sun.solar_position", of(jd), lambda t: sun.solar_position(t)[1:4], lambda t: X.degrees(*S.sun(S.cent(t))), "grr", cost=6)
case("sun.solar_longitude", of(jd), lambda t: (sun.solar_longitude(t), sun.solar_latitude(t), sun.solar_distance_au(t)), lambda t: X.degrees(*S.sun(S.cent(t))), "grr", cost=6)
case("sun.equation_of_time", of(jd), sun.equation_of_time, X.equation_of_time, "r", old=v110.equation_of_time)
case("sun.solar_longitude_meeus", of(jd), sun.solar_longitude_meeus, X.solar_longitude_meeus, "g")
case("sun.solar_distance_au_meeus", of(jd), sun.solar_distance_au_meeus, X.solar_distance_meeus, "r")
case("moon.lunar_position", of(jd), lambda t: moon.lunar_position(t)[1:4], lambda t: (lambda a: X.degrees(a[0], a[1], a[2] / S.AU_KM))(S.elp(S.cent(t))), "grr", cost=40)
case("moon.lunar_longitude_meeus", of(jd), moon.lunar_longitude_meeus, lambda t: X.moon47(t)[0], "g", cost=2)
case("moon.lunar_latitude_meeus", of(jd), moon.lunar_latitude_meeus, lambda t: X.moon47(t)[1], "r", cost=2)
case("moon.lunar_distance_km_meeus", of(jd), moon.lunar_distance_km_meeus, lambda t: X.moon47(t)[2], "r", cost=2)
for _b in PLANETS:
    _cost = 80 if _b in OUTER else 14
    case(f"planetary.compute_position({_b})", of(jd), lambda t, b=_b: planetary.compute_position(b, t)[1:4], lambda t, b=_b: X.spherical(*S.geocentric(b, S.cent(t))), "ppr", cost=_cost)
    case(f"planetary.compute_position_meeus({_b})", of(jd), lambda t, b=_b: planetary.compute_position_meeus(b, t)[1:4], lambda t, b=_b: X.keplerian(b, t), "ppr", cost=2)

# ── the orbital bridge (ADR 008): falak's solver and state, under 1.1.0's names ─────────────────────────────────────

def eccentricity(r):
    """Mostly the planets', and up to the edge of an ellipse, where the solver's E and e sin E cancel."""
    return r.choice((r.uniform(0.0, 0.3), r.uniform(0.0, 0.97), 1.0 - lg(r, 1e-9, 0.1), 0.0))


def semi_major(r):
    return r.choice((lg(r, 0.05, 1000.0), r.uniform(0.3, 40.0), -lg(r, 0.05, 1000.0)))


def speed_args(r):
    """A radius the orbit reaches: below 2a on an ellipse, any on a hyperbola."""
    a = semi_major(r)
    return (a * r.uniform(0.02, 1.98) if a > 0.0 else lg(r, 0.01, 1000.0)), a


def _state(body, jd, fn=orbital.heliocentric_state):
    position, velocity = fn(body, jd)
    return [*position, *velocity]


case("orbital.solve_kepler", of(lambda r: r.choice((angle(r), r.uniform(-PI, PI))), eccentricity), orbital.solve_kepler, X.true_anomaly, "a",
     edges=[(1.0, 0.5), (1.0, 0.0), (0.5, 0.25), (3.0, 0.9999), (-3.0, 0.9999), (1e-6, 0.999999), (PI, 0.5), (-PI, 0.5)])
case("orbital.orbital_period_days", of(lambda r: lg(r, 0.05, 1000.0)), orbital.orbital_period_days, X.orbital_period_days, "r", old=v110.orbital_period_days,
     edges=[(1.0,), (1.524,), (39.48,)])
case("orbital.orbital_velocity_km_s", speed_args, orbital.orbital_velocity_km_s, X.orbital_speed_km_s, "r", old=v110.orbital_velocity_km_s,
     edges=[(1.0, 1.0), (0.3075, 0.387099), (1.0, -2.0)])
for _b in PLANETS:
    case(f"orbital.heliocentric_state({_b})", of(jd), lambda t, b=_b: _state(b, t), lambda t, b=_b: X.kepler_state(b, t), "vvvvvv", cost=2,
         old=lambda t, b=_b: _state(b, t, v110.heliocentric_state))
    case(f"orbital.compute_position({_b})", of(jd), lambda t, b=_b: orbital.compute_position(b, t)[1:4], lambda t, b=_b: X.keplerian(b, t), "ppr", cost=2)

for _b in BODIES:
    _cost = 120 if _b in OUTER else 45 if _b == "Moon" else 25
    case(f"apparent.apparent({_b})", of(near_now), lambda t, b=_b: apparent._apparent(b, t)[1:4], lambda t, *s, b=_b: X.degrees(*S.apparent(b, t, *s)), "ppr", cost=_cost,
         prepare=None if _b in ("Sun", "Moon") else start(_b),
         old=None if _b in ("Sun", "Moon") else lambda t, b=_b: (lambda a: (a[0] + nutation.nutation_longitude(t), *a[1:]))(v110.planet_aberrated(b, t)))

# ── the observer and the chart ───────────────────────────────────────────────────────────────────────────────────────
def altitude(r):
    return r.choice((r.uniform(-1.6, 90.0), r.uniform(-1.6, 2.0), r.uniform(-90.0, 0.0), 90.0))


case("refraction.refraction_bennett", of(altitude), refraction.refraction_bennett, X.bennett, "r")
case("refraction.refraction_saemundsson", of(altitude), refraction.refraction_saemundsson, X.saemundsson, "r")
case("refraction.apparent_to_true", of(altitude), refraction.apparent_to_true, lambda h: h - X.bennett(h), "r")
case("refraction.true_to_apparent", of(altitude), refraction.true_to_apparent, lambda h: h + X.saemundsson(h), "r")
case("refraction.refraction_with_conditions", lambda r: (altitude(r), r.uniform(500.0, 1080.0), r.uniform(-40.0, 45.0)), refraction.refraction_with_conditions,
     lambda h, p, c: X.bennett(h) * (p / TR.Real(1010)) * (283 / (TR.Real(273) + c)), "r")
case("parallax.geocentric_params", lambda r: observer(r)[::2], parallax.geocentric_params, X.geocentric_params, "rr", old=v110.geocentric_params)
case("parallax.horizontal_parallax", lambda r: (lg(r, 6400.0, 1e10),), parallax.horizontal_parallax, lambda d: TR.asin(TR.Real(S.EARTH_KM) / d) / S.deg(), "r")
case("parallax.horizontal_parallax_au", of(dist), parallax.horizontal_parallax_au, lambda d: TR.asin(TR.Real(S.EARTH_KM) / (d * TR.Real(S.AU_KM))) / S.deg(), "r")
case("parallax.parallax_in_altitude", lambda r: (r.uniform(-90.0, 90.0), r.uniform(0.0, 1.03)), parallax.parallax_in_altitude, lambda h, p: p * TR.cos(h * S.deg()), "r")
case("parallax.topocentric_moon", moon_args, lambda *a: parallax.topocentric_moon(*a[:5], a[5:]), X.topocentric, "pp", old=lambda *a: v110.topocentric_moon(*a[:5], a[5:]),
     edges=((120.0, 90.0, 384400.0, 30.0, 23.44, 45.0, 0.0, 0.0), (120.0, 89.999999, 384400.0, 30.0, 23.44, 45.0, 0.0, 0.0)))
case("parallax.correct_lunar_position", lambda r: (jd(r), *observer(r)), lambda t, *o: parallax.correct_lunar_position(t, o), X.correct_lunar_position, "pp", cost=45,
     old=lambda t, *o: v110.correct_lunar_position(t, o))
for _b in BODIES:
    _cost = 90 if _b in OUTER else 45 if _b == "Moon" else 16
    case(f"physical.apparent_diameter({_b})", of(jd), lambda t, b=_b: physical.apparent_diameter(b, t), lambda t, b=_b: X.diameter(b, t), "r", cost=_cost,
         old=lambda t, b=_b: v110.apparent_diameter(b, t))
    if _b != "Sun":
        case(f"physical.phase_angle({_b})", of(jd), lambda t, b=_b: physical.phase_angle(b, t), lambda t, b=_b: X.phase_angle(b, t) / S.deg(), "g", cost=_cost,
             old=lambda t, b=_b: v110.phase_angle(b, t))
        case(f"physical.illuminated_fraction({_b})", of(jd), lambda t, b=_b: physical.illuminated_fraction(b, t), lambda t, b=_b: (1 + TR.cos(X.phase_angle(b, t))) / 2, "r", cost=_cost)
        case(f"physical.elongation({_b})", of(jd), lambda t, b=_b: physical.elongation(b, t), lambda t, b=_b: X.elongation(b, t) / S.deg(), "g", cost=_cost,
             old=lambda t, b=_b: v110.elongation(b, t))
case("physical.separation", lambda r: X.two_directions(r, lon, lat, lg, sgn), physical.separation, X.separation, "a",
     old=lambda a, b, c, d: math.acos(max(-1.0, min(1.0, X.cos_separation(a, b, c, d)))))
case("zodiac.tropical_sign", of(lon), lambda x: zodiac.tropical_sign(x)[1], lambda x: (lambda y: y - 30 * TR.floor(y / 30))(TR.mod(TR.Real(x), TR.Real(360))), "r")
case("zodiac.lahiri_ayanamsa", of(jd), zodiac.lahiri_ayanamsa, X.lahiri, "r")
case("zodiac.tropical_to_sidereal", of(lon, jd), zodiac.tropical_to_sidereal, lambda x, t: x - X.lahiri(t) - S.nutation_b(S.cent(t))[0] / 3600, "g", cost=3)
case("zodiac.sidereal_to_tropical", of(lon, jd), zodiac.sidereal_to_tropical, lambda x, t: x + X.lahiri(t) + S.nutation_b(S.cent(t))[0] / 3600, "g", cost=3)
case("house.ascendant", of(lon, lat, eps), house.ascendant, X.ascendant, "g", old=v110.ascendant)
case("house.midheaven", of(lon, eps), house.midheaven, X.midheaven, "g")
def off_the_edges(r):
    return r.uniform(0.0, 360.0)                                          # at 90° and 270° exactly it is one too


def below_the_poles(r):
    return r.uniform(-89.9, 89.9)                                        # at a pole the ascendant is a whole sign's edge, to the last bit


def by_a_sign(r):
    """Seen from the equator, the ascendant within 1e-4 degree of a sign's first."""
    a, e = math.radians(30.0 * r.randrange(1, 12) + sgn(r) * lg(r, 1e-8, 1e-4)), eps(r)
    return math.degrees(math.atan2(-math.cos(a) / math.cos(math.radians(e)), math.sin(a))), 0.0, e


case("house.compute_houses(WholeSign, by a sign's edge)", by_a_sign, lambda a, b, c: house.compute_houses("WholeSign", a, b, c)[:12], lambda a, b, c: X.houses("WholeSign", a, b, c)[:12], "*g")
for _s in ("Equal", "WholeSign", "Porphyry"):
    case(f"house.compute_houses({_s})", (of(off_the_edges, below_the_poles, eps) if _s == "WholeSign" else of(lon, lat, eps)), lambda a, b, c, s=_s: house.compute_houses(s, a, b, c), lambda a, b, c, s=_s: X.houses(s, a, b, c), "*g")
case("house.compute_houses(Placidus)", lambda r: (lambda e: (lon(r), r.choice((r.uniform(-1.0, 1.0), sgn(r) * (1.0 - lg(r, 1e-3, 0.5)))) * (89.999 - e), e))(eps(r)),
     lambda a, b, c: house.compute_houses("Placidus", a, b, c), lambda a, b, c, s: X.houses("Placidus", a, b, c, s), "*g", cost=2,
     prepare=lambda a, b, c: house.compute_houses("Placidus", a, b, c))
case("aspect.angular_separation", lambda r: r.choice((of(lon, lon), near_an_aspect))(r), aspect.angular_separation, X.circle_separation, "g", old=v110.angular_separation)
def near_an_aspect(r):
    a = r.uniform(0.0, 360.0)
    if r.random() < 0.3:                                                     # beside exact, down to a hundred-thousandth of a degree
        return a, a + sgn(r) * (r.choice((0.0, 60.0, 90.0, 120.0, 180.0)) + sgn(r) * lg(r, 1e-5, 1.0))
    return a, a + sgn(r) * (r.choice((0.0, 60.0, 90.0, 120.0, 180.0)) + r.uniform(-12.0, 12.0))


case("aspect.find_aspect", near_an_aspect, lambda a, b: aspect.find_aspect(a, b) or (None,) * 4, lambda a, b: (X.aspects(a, b) or [(None,) * 4])[0], "sgrr")
case("aspect.find_aspect_with_orbs", lambda r: (lambda a, k: (a, a + k))(float(r.randrange(360)), float(r.choice((0, 60, 90, 120, 180)))),
     lambda a, b: aspect.find_aspect_with_orbs(a, b, [(k, 0.0) for k in aspect.ANGLE]), lambda a, b: (*X.aspects(a, b)[0][:2], TR.Real(0), TR.Real(1)), "sgrr")
case("aspect.find_all_aspects", near_an_aspect, lambda a, b: [x for k in aspect.find_all_aspects(a, b) for x in k[1:]] or [None], lambda a, b: [x for k in X.aspects(a, b) for x in k[1:]] or [None], "*r")
case("star.position_at", lambda r: (*(lambda s: (s[2], s[3], s[4], s[5]))(r.choice(star.catalogue())), jd(r)), lambda a, d, pa, pd, t: star.position_at(("", "", a, d, pa, pd, 0.0), t),
     X.star_at, "pp")

# ── motion, eclipses' geometry, the kernel's arithmetic ──────────────────────────────────────────────────────────────
for _b in ("Moon", "Sun", "Mercury", "Mars", "Pluto"):
    case(f"transit.daily_motion({_b})", of(near_now), lambda t, b=_b: transit.daily_motion(b, t), lambda t, b=_b: X.daily_motion(b, t), "r", cost=250 if _b == "Pluto" else 90 if _b == "Moon" else 50)
for _k in (True, False):
    case(f"eclipse.syzygy({'solar' if _k else 'lunar'})", lambda r, k=_k: (float(r.randrange(-12000, 12000)) + (0.0 if k else 0.5),), lambda k, s=_k: X.no_moon(eclipse.syzygy(k, s)),
         lambda k, s=_k: X.syzygy(k, s), "*r", cost=2)
case("phase.phase_angle", of(near_now), phase.phase_angle, lambda t: (S.aberrated("Moon", t)[0] - S.aberrated("Sun", t)[0]) / S.deg(), "g", cost=45)
def by_an_elongation(*targets):
    """A date some seconds to minutes from the moment the Moon's elongation is one of these."""
    def sample(r):
        t, want = near_now(r), r.choice(targets)
        for _ in range(4):
            t += transit.half_turn(want - phase.phase_angle(t)) / 12.2
        return (t + sgn(r) * lg(r, 1e-5, 2e-3),)
    return sample


case("phase.current_phase", by_an_elongation(45.0, 135.0, 225.0, 315.0), lambda t: (phase.current_phase(t),),
     lambda t: [("NewMoon", "FirstQuarter", "FullMoon", "LastQuarter")[int(float(X.elongation_turn(t) * 4 + Q(1, 2))) % 4]], "s", cost=45)
case("phase.lunation_number", by_an_elongation(0.0), lambda t: (phase.lunation_number(t),), lambda t: [X.lunation(t)], "s", cost=45)


def by_a_threshold(body):
    """A date near a station at which the motion is, within a few thousandths, the one that calls it stationary."""
    def sample(r):
        t, want = phenomena.next_station(body, near_now(r))[2], transit.THRESHOLD[body] * sgn(r) * (1.0 + sgn(r) * lg(r, 1e-5, 8e-4))
        for _ in range(6):
            f = transit.daily_motion(body, t) - want
            t -= f / (transit.daily_motion(body, t + 0.5) - transit.daily_motion(body, t - 0.5))
        return (t,)
    return sample


for _b in ("Mercury", "Venus", "Mars", "Jupiter"):
    case(f"transit.motion_state({_b})", by_a_threshold(_b), lambda t, b=_b: (transit.motion_state(b, t),), lambda t, b=_b: [X.motion_state(b, t)], "s", cost=300 if _b == "Jupiter" else 100)
case("jpl.chebyshev", lambda r: (r.uniform(-1.0, 1.0), *(sgn(r) * 10.0 ** (8 - k + r.uniform(-1.0, 1.0)) for k in range(r.randrange(2, 15)))), lambda s, *c: spk.chebyshev(c, s), X.chebyshev, "rr")
case("jpl.tdb_minus_tt", of(jd), spk.tdb_minus_tt, X.tdb_minus_tt, "r")
case("jpl.aberrate", lambda r: (*direction(r), *vec(r, 1e-5, 2e-4), r.uniform(0.98, 1.02)), lambda *a: spk.aberrate(a[:3], a[3:6], a[6]), X.relativistic_aberration, "vvv")

# ── the searches ─────────────────────────────────────────────────────────────────────────────────────────────────────
# The start of a search is not moved: the event does not depend on it. `tol` is what the search's documentation or its own tolerance allows.

def search(name, sample, model, truth, kinds, tol, cost, old=None):
    """`model` gives the event; its time is beside the exact one, where the truth starts."""
    case(name, sample, model, truth, kinds, tol=tol, cost=cost, prepare=model, old=old)


DAY_1E6, DAY_1E8 = 1e-6, 1e-8
for _b in PLANETS:
    _c = 400 if _b in OUTER else 120
    search(f"phenomena.next_station({_b})", of(near_now), lambda t, b=_b: phenomena.next_station(b, t)[2:], lambda t, m, b=_b: Z.station(b, m), "rg", (DAY_1E6, 2e-6), _c,
           old=lambda t, b=_b: v110.next_station(b, t)[2:])
    search(f"phenomena.next_conjunction({_b})", of(near_now), lambda t, b=_b: phenomena.next_conjunction(b, t)[2:], lambda t, m, b=_b: Z.beside_the_sun(b, m, 0), "rg", (DAY_1E6, 2e-6), _c)
for _b in ("Mars", *OUTER):
    search(f"phenomena.next_opposition({_b})", of(near_now), lambda t, b=_b: phenomena.next_opposition(b, t)[2:], lambda t, m, b=_b: Z.beside_the_sun(b, m, 180), "rg", (DAY_1E6, 2e-6),
           400 if _b in OUTER else 120)
for _b in ("Mercury", "Venus"):
    search(f"phenomena.next_greatest_elongation({_b})", of(near_now), lambda t, b=_b: phenomena.next_greatest_elongation(b, t)[2:], lambda t, m, b=_b: Z.greatest_elongation(b, m), "rg",
           (DAY_1E6, 1e-9), 120, old=lambda t, b=_b: v110.next_greatest_elongation(b, t)[2:])
for _b in ("Mercury", "Saturn"):
    search(f"transit.next_retrograde_station({_b})", of(near_now), lambda t, b=_b: (transit.next_retrograde_station(b, t),), lambda t, m, b=_b: Z.station(b, m)[:1], "r", (DAY_1E6,),
           400 if _b in OUTER else 120, old=lambda t, b=_b: (v110.next_retrograde_station(b, t),))
for _b in ("Sun", "Moon", "Mercury", "Mars", "Jupiter"):
    search(f"transit.next_ingress({_b})", of(near_now), lambda t, b=_b: transit.next_ingress(b, t), lambda t, m, b=_b: Z.ingress(b, m), "sr", (0, DAY_1E8), 300 if _b == "Jupiter" else 100)
for _p in phase.TARGET:
    search(f"phase.next_phase({_p})", of(near_now), lambda t, p=_p: phase.next_phase(p, t)[1:], lambda t, m, p=_p: Z.lunar_phase(p, m), "rg", (DAY_1E8, 2e-7), 150)
for _p in event.SEASONS:
    search(f"event.next_season({_p})", of(near_now), lambda t, p=_p: (event.next_season(p, t),), lambda t, m, p=_p: Z.season(p, m), "r", (DAY_1E8,), 60)
for _a, _b, _o in (("Sun", "Moon", False), ("Venus", "Mars", False), ("Moon", "Jupiter", True), ("Mars", "Saturn", True)):
    search(f"event.find_synodic_event({_a}, {_b})", of(near_now), lambda t, a=_a, b=_b, o=_o: event.find_synodic_event(a, b, t, o)[2:4], lambda t, m, a=_a, b=_b, o=_o: Z.synodic(a, b, o, m),
           "rg", (DAY_1E8, 2e-7), 300)
for _k in (True, False):
    case(f"eclipse.next_eclipse({'solar' if _k else 'lunar'})", of(near_now), lambda t, k=_k: eclipse.next_eclipse(t, k), lambda t, k=_k: Z.next_eclipse(t, k), "srrr", cost=60,
         old=None)


def day_and_place(r):
    y, m, d = r.randrange(1550, 2450), r.randrange(1, 13), r.randrange(1, 29)
    return y, m, d, r.choice((r.uniform(-60.0, 60.0), r.uniform(-60.0, 60.0), r.uniform(-89.0, 89.0), 0.0)), r.uniform(-180.0, 180.0)


for _b in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter"):
    search(f"riseset.rise_set_transit({_b})", day_and_place, lambda *a, b=_b: riseset.rise_set_transit(b, *a), lambda y, m, d, f, g, got, b=_b: Z.rise_set_transit(b, y, m, d, f, g, got), "rrr",
           (2e-8, 2e-8, 2e-8), 200 if _b == "Jupiter" else 100, old=lambda *a, b=_b: v110.rise_set_transit(b, *a))

# ── the kernel ───────────────────────────────────────────────────────────────────────────────────────────────────────
if Z.kernel_here():
    def epoch(r):
        return r.uniform(-3.0e9, 3.0e9)

    case("jpl.state_et(Moon, Earth)", of(epoch), lambda et: Z.kernel().state_et(301, 399, et), lambda et: Z.state(301, 399, et), "vvvvvv", cost=2)
    case("jpl.state_et(Mercury, Earth)", of(epoch), lambda et: Z.kernel().state_et(199, 399, et), lambda et: Z.state(199, 399, et), "vvvvvv", cost=2)
    for _b in BODIES:
        case(f"jpl.apparent_position({_b})", lambda r: (r.uniform(2417000.5, 2486000.5),), lambda t, b=_b: Z.kernel().apparent_position(b, t)[1:4], lambda t, b=_b: Z.kernel_apparent(b, t), "ppr", cost=6)
    case("jpl.start_jd", of(epoch), lambda et: calendar.J2000_0 + et / spk.SECONDS_PER_DAY, lambda et: S.J2000 + et / TR.Real(86400), "r")

__all__ = ["JyotishError"]
