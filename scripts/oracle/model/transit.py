"""transit.rs: motion in longitude, sign ingresses, retrograde stations at the zero of the rate (A1)."""
from .apparent import apparent_longitude
from .num import abs_, finite_at, invalid, rem_euclid, shown
from .summing import comes_back, find_root, search_start
from .zodiac import SIGNS, sign_of

THRESHOLD = {"Mercury": 0.10, "Venus": 0.06, "Mars": 0.04, "Jupiter": 0.012, "Saturn": 0.007, "Uranus": 0.003, "Neptune": 0.002, "Pluto": 0.002,
             "Sun": 0.0, "Moon": 0.0}
SPAN = {"Moon": (0.25, 5.0), "Sun": (1.0, 40.0), "Mercury": (1.0, 800.0), "Venus": (1.0, 800.0), "Mars": (1.0, 800.0), "Jupiter": (2.0, 1200.0),
        "Saturn": (3.0, 3000.0), "Uranus": (5.0, 4500.0), "Neptune": (5.0, 6500.0), "Pluto": (5.0, 12500.0)}


def half_turn(diff):
    return diff - 360.0 if diff > 180.0 else diff + 360.0 if diff < -180.0 else diff


def daily_motion(planet, jd):
    h = 0.1 if planet == "Moon" else 1.0
    before, after = apparent_longitude(planet, jd - h), apparent_longitude(planet, jd + h)
    return finite_at(jd, half_turn(after - before) / (2.0 * h))


RATE_STEP = 0.125                                                         # days, a power of two, so that jd ± h is exact


def rate(f, jd):
    """The rate of `f`, an angle in degrees, in degrees a day: the fourth-order central difference."""
    h = RATE_STEP
    near = half_turn(f(jd + h) - f(jd - h))
    far = half_turn(f(jd + 2.0 * h) - f(jd - 2.0 * h))
    return (8.0 * near - far) / (12.0 * h)


def longitude_rate(planet, jd):
    """The rate of the apparent longitude."""
    return rate(lambda t: apparent_longitude(planet, t), jd)


def turning_point(f, a, b):
    """(t, f(t)) where the angle `f` turns back between a and b, or None where its rate has one sign at both."""
    at_a, at_b = rate(f, a), rate(f, b)
    if (at_a < 0.0) == (at_b < 0.0):
        return None
    t = find_root(lambda x: rate(f, x), a, b, at_a, at_b, 1e-6)
    return t, f(t)


def motion_state(planet, jd):
    motion = daily_motion(planet, jd)
    if planet in ("Sun", "Moon"):
        return "Direct"
    if abs_(motion) < THRESHOLD[planet]:
        return "StationaryRetrograde" if daily_motion(planet, jd - 5.0) > 0.0 else "StationaryDirect"
    return "Direct" if motion > 0.0 else "Retrograde"


def next_ingress(planet, jd):
    begin = search_start(jd, 1e-8)
    start = SIGNS.index(sign_of(apparent_longitude(planet, begin))[0])
    step, window = SPAN[planet]

    def past(longitude):
        return lambda t: rem_euclid(apparent_longitude(planet, t) - longitude + 540.0, 360.0) - 180.0
    side = past(float(start) * 30.0 + 15.0)                               # of the sign's middle: it is in the sign from −15 up to 15
    before, a = begin - step, begin
    side_before, side_a = side(before), side(a)
    ends = None
    while a - begin < window:
        b = a + step
        side_b = side(b)
        if comes_back(*(15.0 - abs_(x) for x in (side_before, side_a, side_b))):
            turn = turning_point(side, before, b)                         # a planet that dips over the sign's edge and back within a step (A21)
            if turn and turn[0] > begin and not -15.0 <= turn[1] < 15.0:
                ends = max(before, begin), turn[0], turn[1]
                break
        if not -15.0 <= side_b < 15.0:
            ends = a, b, side_b
            break
        before, a, side_before, side_a = a, b, side_a, side_b
    if ends is None:
        raise invalid(f"no {planet} ingress within {shown(window)} days")
    a, b, off = ends
    onward = off > 0.0
    offset = past(float((start + 1) % 12 if onward else start) * 30.0)
    return SIGNS[(start + (1 if onward else 11)) % 12], find_root(offset, a, b, offset(a), offset(b), 1e-8)


def next_retrograde_station(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("Sun and Moon do not go retrograde")
    step, max_steps = 5.0, 200
    jd_a = search_start(jd, 1e-6)
    motion_a = longitude_rate(planet, jd_a)
    if motion_a < 0.0:
        for _ in range(max_steps):
            jd_a += step
            motion_a = longitude_rate(planet, jd_a)
            if motion_a > 0.0:
                break
    jd_b = jd_a
    for _ in range(max_steps):
        jd_b += step
        motion_b = longitude_rate(planet, jd_b)
        if motion_b < 0.0:
            return find_root(lambda t: longitude_rate(planet, t), jd_a, jd_b, motion_a, motion_b, 1e-6)
        jd_a, motion_a = jd_b, motion_b
    raise invalid("retrograde station search did not converge")
