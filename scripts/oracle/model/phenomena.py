"""phenomena.rs: elongations, stations, oppositions and conjunctions of the planets."""
from .apparent import aberrated_lon_lat
from .coords import normalize_degrees
from .num import abs_, finite_at, invalid, signum, to_degrees
from .physical import separation
from .summing import find_root, search_start
from .transit import half_turn, longitude_rate

MAX_SEARCH_STEPS, BISECT_TOL, INNER = 500, 1e-6, ("Mercury", "Venus")


def longitude_at(planet, jd):
    return aberrated_lon_lat(planet, jd)[0]


def elongation_from_sun(planet, jd):
    """Signed: east of the Sun is positive."""
    if planet in ("Sun", "Moon"):
        raise invalid("elongation is not defined for Sun or Moon")
    sun, body = aberrated_lon_lat("Sun", jd), aberrated_lon_lat(planet, jd)
    psi = to_degrees(separation(*body, *sun))
    return finite_at(jd, -psi if normalize_degrees(body[0] - sun[0]) > 180.0 else psi)


def elongation_rate(planet, jd):
    """The rate of |elongation|, degrees a day: the fourth-order central difference over a quarter of a day."""
    h = 0.125
    e = [abs_(elongation_from_sun(planet, jd + k * h)) for k in (-2.0, -1.0, 1.0, 2.0)]
    return (8.0 * (e[2] - e[1]) - (e[3] - e[0])) / (12.0 * h)


def next_greatest_elongation(planet, jd):
    if planet not in INNER:
        raise invalid(f"greatest elongation is only defined for inner planets, not {planet}")
    begin = at = search_start(jd, BISECT_TOL)
    before, now = abs_(elongation_from_sun(planet, at - 1.0)), abs_(elongation_from_sun(planet, at))
    for _ in range(MAX_SEARCH_STEPS):
        after = abs_(elongation_from_sun(planet, at + 1.0))
        if now >= before and now > after:
            lo, hi = at - 1.0, at + 1.0
            peak = find_root(lambda t: elongation_rate(planet, t), lo, hi, elongation_rate(planet, lo), elongation_rate(planet, hi), BISECT_TOL)
            if peak > begin:
                e = elongation_from_sun(planet, peak)
                return planet, "GreatestElongationEast" if e > 0.0 else "GreatestElongationWest", peak, e
        before, now, at = now, after, at + 1.0
    raise invalid(f"greatest elongation search did not converge for {planet} within {MAX_SEARCH_STEPS} days")


def next_station(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("Sun and Moon do not have stations")
    a = search_start(jd, BISECT_TOL)
    motion_a = longitude_rate(planet, a)
    for _ in range(MAX_SEARCH_STEPS):
        b = a + 5.0
        motion_b = longitude_rate(planet, b)
        if signum(motion_a) != signum(motion_b):
            at = find_root(lambda t: longitude_rate(planet, t), a, b, motion_a, motion_b, BISECT_TOL)
            return planet, "Station", at, elongation_from_sun(planet, at)
        a, motion_a = b, motion_b
    raise invalid(f"station search did not converge for {planet}")


def next_opposition(planet, jd):
    if planet in ("Sun", "Moon", *INNER):
        raise invalid(f"opposition is only defined for outer planets, not {planet}")

    def off(t):
        return normalize_degrees(longitude_at(planet, t) - longitude_at("Sun", t)) - 180.0
    a = search_start(jd, BISECT_TOL)
    ea = off(a)
    for _ in range(MAX_SEARCH_STEPS):
        b = a + 5.0
        eb = off(b)
        if signum(ea) != signum(eb) and abs_(ea) < 90.0 and abs_(eb) < 90.0:
            at = find_root(off, a, b, ea, eb, BISECT_TOL)
            return planet, "Opposition", at, elongation_from_sun(planet, at)
        a, ea = b, eb
    raise invalid(f"opposition search did not converge for {planet}")


def next_conjunction(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("conjunction with Sun is not defined for Sun or Moon")

    def dlon(t):
        return half_turn(normalize_degrees(longitude_at(planet, t) - longitude_at("Sun", t)))
    a = search_start(jd, BISECT_TOL)
    ea = elongation_from_sun(planet, a)
    for _ in range(MAX_SEARCH_STEPS):
        b = a + 5.0
        eb = elongation_from_sun(planet, b)
        if signum(ea) != signum(eb) and abs_(ea) < 90.0 and abs_(eb) < 90.0:
            at = find_root(dlon, a, b, dlon(a), dlon(b), BISECT_TOL)
            return planet, "Conjunction", at, elongation_from_sun(planet, at)
        a, ea = b, eb
    raise invalid(f"conjunction search did not converge for {planet}")
