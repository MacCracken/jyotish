"""house.rs: the angles and the four house systems."""
from .coords import deg_to_rad, normalize_degrees, rad_to_deg
from .num import PI, abs_, asin, atan2, cos, fixed, floor, invalid, is_finite, math_error, shown, sin, sin_cos, sqrt, tan

SYSTEMS = ("Placidus", "Equal", "WholeSign", "Porphyry")


def ascendant(lst_deg, lat_deg, obliquity_deg):
    """The point that rises is within the half circle on from the Midheaven. Past the polar circles the formula can give the one that sets (A22)."""
    lst, lat, eps = deg_to_rad(lst_deg), deg_to_rad(lat_deg), deg_to_rad(obliquity_deg)
    asc = normalize_degrees(rad_to_deg(atan2(cos(lst), -(sin(lst) * cos(eps) + tan(lat) * sin(eps)))))
    return normalize_degrees(asc + 180.0) if arc_between(midheaven(lst_deg, obliquity_deg), asc) > 180.0 else asc


def midheaven(lst_deg, obliquity_deg):
    lst, eps = deg_to_rad(lst_deg), deg_to_rad(obliquity_deg)
    return normalize_degrees(rad_to_deg(atan2(sin(lst), cos(lst) * cos(eps))))


def compute_houses(system, lst_deg, lat_deg, obliquity_deg):
    """(the twelve cusps, ascendant, midheaven)."""
    asc, mc = ascendant(lst_deg, lat_deg, obliquity_deg), midheaven(lst_deg, obliquity_deg)
    if system == "Equal":
        cusps = [normalize_degrees(asc + float(i) * 30.0) for i in range(12)]
    elif system == "WholeSign":
        start = floor(asc / 30.0) * 30.0
        cusps = [normalize_degrees(start + float(i) * 30.0) for i in range(12)]
    elif system == "Porphyry":
        cusps = porphyry_houses(asc, mc)
    else:
        cusps = placidus_houses(asc, mc, lst_deg, lat_deg, obliquity_deg)
    if not all(map(is_finite, (*cusps, asc, mc))):
        raise math_error(f"no finite houses at sidereal time {shown(lst_deg)}°, latitude {shown(lat_deg)}°")
    return (*cusps, asc, mc)


def arc_between(a, b):
    arc = b - a
    return arc + 360.0 if arc < 0.0 else arc


def porphyry_houses(asc, mc):
    n = normalize_degrees
    dsc, ic = n(asc + 180.0), n(mc + 180.0)
    q1, q2, q3, q4 = arc_between(asc, ic), arc_between(ic, dsc), arc_between(dsc, mc), arc_between(mc, asc)
    return [asc, n(asc + q1 / 3.0), n(asc + 2.0 * q1 / 3.0), ic, n(ic + q2 / 3.0), n(ic + 2.0 * q2 / 3.0),
            dsc, n(dsc + q3 / 3.0), n(dsc + 2.0 * q3 / 3.0), mc, n(mc + q4 / 3.0), n(mc + 2.0 * q4 / 3.0)]


def placidus_houses(asc, mc, lst_deg, lat_deg, obliquity_deg):
    limit = 90.0 - abs_(obliquity_deg)
    if abs_(lat_deg) >= limit:
        raise invalid(f"Placidus houses undefined at latitude {shown(lat_deg)}° (|φ| must be < {fixed(limit, 2)}°)")
    ramc, lat, eps = deg_to_rad(lst_deg), deg_to_rad(lat_deg), deg_to_rad(obliquity_deg)
    cusps = [0.0] * 12
    cusps[0], cusps[3], cusps[6], cusps[9] = asc, normalize_degrees(mc + 180.0), normalize_degrees(asc + 180.0), mc
    for idx, fraction, above in ((10, 1.0 / 3.0, True), (11, 2.0 / 3.0, True), (1, 2.0 / 3.0, False), (2, 1.0 / 3.0, False)):
        cusp = placidus_cusp(ramc, fraction, above, lat, eps)
        if cusp is None:
            raise math_error(f"Placidus cusp {idx + 1} did not converge (latitude {shown(lat_deg)}°)")
        cusps[idx] = cusp
        cusps[(idx + 6) % 12] = normalize_degrees(cusp + 180.0)
    return cusps


def placidus_cusp(ramc, fraction, above, lat, eps):
    """The cusp's right ascension α solves α = RAMC + f·DSA, or RAMC + π − f·NSA below the horizon, by Newton's method: with k = tan φ tan ε < 1 the
    semi-arcs are π/2 ± asin(k sin α), so the slope is never under 1/3 and the root is one (A14)."""
    k = tan(lat) * tan(eps)
    ra = ramc + fraction * PI / 2.0 if above else ramc + PI - fraction * PI / 2.0
    for _ in range(200):
        sin_ra, cos_ra = sin_cos(ra)
        lead = k * sin_ra
        arc = asin(lead)
        target = ramc + fraction * (PI / 2.0 + arc) if above else ramc + PI - fraction * (PI / 2.0 - arc)
        step = (ra - target) / (1.0 - fraction * k * cos_ra / sqrt(1.0 - lead * lead))
        ra -= step
        if abs_(step) < 1e-9:
            return normalize_degrees(rad_to_deg(atan2(sin(ra), cos(ra) * cos(eps))))
    return None
