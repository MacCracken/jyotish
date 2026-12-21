"""transit.rs: motion in longitude, sign ingresses, retrograde stations at the zero of the rate (A1)."""
from .apparent import apparent_longitude
from .num import abs_, finite_at, invalid, rem_euclid, shown
from .summing import find_root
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


def longitude_rate(planet, jd):
    """The rate of the apparent longitude, degrees a day: the fourth-order central difference."""
    h = RATE_STEP
    near = half_turn(apparent_longitude(planet, jd + h) - apparent_longitude(planet, jd - h))
    far = half_turn(apparent_longitude(planet, jd + 2.0 * h) - apparent_longitude(planet, jd - 2.0 * h))
    return (8.0 * near - far) / (12.0 * h)


def motion_state(planet, jd):
    motion = daily_motion(planet, jd)
    if planet in ("Sun", "Moon"):
        return "Direct"
    if abs_(motion) < THRESHOLD[planet]:
        return "StationaryRetrograde" if daily_motion(planet, jd - 5.0) > 0.0 else "StationaryDirect"
    return "Direct" if motion > 0.0 else "Retrograde"


def next_ingress(planet, jd):
    start = sign_of(apparent_longitude(planet, jd))[0]
    step, window = SPAN[planet]
    jd_a = jd_b = jd
    entered = None
    while jd_b - jd < window:
        jd_b = jd_a + step
        sign = sign_of(apparent_longitude(planet, jd_b))[0]
        if sign != start:
            entered = sign
            break
        jd_a = jd_b
    if entered is None:
        raise invalid(f"no {planet} ingress within {shown(window)} days")
    i, j = SIGNS.index(entered), SIGNS.index(start)
    cusp = float(i if i == (j + 1) % 12 else j) * 30.0

    def offset(t):
        return rem_euclid(apparent_longitude(planet, t) - cusp + 540.0, 360.0) - 180.0
    return entered, find_root(offset, jd_a, jd_b, offset(jd_a), offset(jd_b), 1e-8)


def next_retrograde_station(planet, jd):
    if planet in ("Sun", "Moon"):
        raise invalid("Sun and Moon do not go retrograde")
    step, max_steps = 5.0, 200
    jd_a, motion_a = jd, longitude_rate(planet, jd)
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
