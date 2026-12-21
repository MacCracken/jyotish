"""Whether each search gives the first event after its date, and the next one when it is asked again from there (ADR 002 A19 to A21, A24).

    python3 -I -B scripts/oracle/truth/first.py [dates [workers]]      # exit 1 on an event passed over, given twice or not there

searches.py holds the moment of what a search gives; this holds that nothing was before it. From a date each search is asked twice, the second time from what it
gave, and the way to its answer is gone over in steps of a half to a tenth of its own, on the curve itself: a change of sign, or a turn beside zero that a ternary
search follows down, is an event. Besides dates by chance there are EDGES: every pair of events in one step, of two bodies from 1900 to 2100 and of a planet and a sign's
edge from 1600 to 2400, each from four places in the search's step. The eclipses go by their own k, from the mean lunation 60 before.
"""
import functools
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from model import apparent, eclipse, event, num, phase, phenomena, transit  # noqa: E402

half_turn, BESIDE = transit.half_turn, 1e-5                               # days: how near an event is told apart from the one a search was asked from
PLANETS = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")


def pair(a, b, opposition):
    target, ask = 180.0 if opposition else 0.0, event.next_opposition if opposition else event.next_conjunction
    step = 0.25 if "Moon" in (a, b) else 2.5
    return lambda t: event.synodic_diff(a, b, t, target), step, 0, lambda t: ask(a, b, t)[2], 90.0


def ingress(body):
    def off(t):
        return num.rem_euclid(apparent.apparent_longitude(body, t) + 15.0, 30.0) - 15.0                 # from the nearest edge of a sign
    return off, transit.SPAN[body][0] / 2.0, 0, lambda t: transit.next_ingress(body, t)[1], 10.0


def curve(what, *of):
    """(the curve whose zeros are the events, a step, the way it has to go through them or 0, the search, how far from zero it still counts)."""
    if what == "pair":
        return pair(*of)
    if what == "ingress":
        return ingress(*of)
    if what == "station":
        return lambda t: transit.longitude_rate(of[0], t), 2.5, 0, lambda t: phenomena.next_station(of[0], t)[2], 90.0
    if what == "retrograde":
        return lambda t: transit.longitude_rate(of[0], t), 2.5, -1, lambda t: transit.next_retrograde_station(of[0], t), 90.0
    if what == "elongation":
        return lambda t: phenomena.elongation_rate(of[0], t), 0.5, -1, lambda t: phenomena.next_greatest_elongation(of[0], t)[2], 90.0
    if what == "conjunction":
        return pair(of[0], "Sun", False)[0], 2.5, 0, lambda t: phenomena.next_conjunction(of[0], t)[2], 90.0
    if what == "opposition":
        return pair(of[0], "Sun", True)[0], 2.5, 0, lambda t: phenomena.next_opposition(of[0], t)[2], 90.0
    if what == "phase":
        return lambda t: half_turn(phase.phase_angle(t) - phase.TARGET[of[0]]), 0.5, 0, lambda t: phase.next_phase(of[0], t)[1], 90.0
    return lambda t: half_turn(apparent.apparent_longitude("Sun", t) - event.SEASONS[of[0]]), 5.0, 0, lambda t: event.next_season(of[0], t), 90.0


def passed(a, b, way, most):
    return (a < 0.0) != (b < 0.0) and abs(a) < most and abs(b) < most and (way == 0 or (b < 0.0) == (way < 0))


def dip(f, lo, hi, sign):
    """Where the curve is on the other side of zero between lo and hi, or None: a ternary search on its size to a microday."""
    while hi - lo > 1e-6:
        a, b = lo + (hi - lo) / 3.0, hi - (hi - lo) / 3.0
        ya, yb = f(a), f(b)
        if (ya < 0.0) != sign:
            return a
        if (yb < 0.0) != sign:
            return b
        lo, hi = (lo, b) if abs(ya) < abs(yb) else (a, hi)
    return None


def skipped(f, step, way, most, lo, hi):
    """The first event the curve has between lo and hi, or None."""
    n = max(2, int((hi - lo) / step) + 1)
    at = [lo + (hi - lo) * k / n for k in range(n + 1)]
    y = [f(t) for t in at]
    for k in range(n):
        if passed(y[k], y[k + 1], way, most):
            return at[k + 1]
        if k and (y[k - 1] < 0.0) == (y[k] < 0.0) == (y[k + 1] < 0.0) and abs(y[k]) <= min(abs(y[k - 1]), abs(y[k + 1])) and abs(y[k]) <= abs(y[k - 1] - 2.0 * y[k] + y[k + 1]):
            found = dip(f, at[k - 1], at[k + 1], y[k] < 0.0)
            if found is not None:
                return found
    return None


def ask(job):
    """[(what is wrong)] of one search asked from a date and from its answer."""
    what, jd = job
    if what[0] == "eclipse":
        return eclipses(what[1], jd)
    f, step, way, search, most = curve(*what)
    f, wrong, last = functools.lru_cache(None)(f), [], jd
    for _ in range(2):
        t = search(last)
        if not t > last:
            wrong.append((job, "not after its date", last, t))
        elif not passed(f(t - BESIDE), f(t + BESIDE), way, most):
            wrong.append((job, "no event", last, t))
        elif t - last > 4.0 * BESIDE:
            before = skipped(f, step, way, most, last + 2.0 * BESIDE, t - 2.0 * BESIDE)
            if before is not None:
                wrong.append((job, "passed over", last, before, t))
        elif last != jd:
            wrong.append((job, "given twice", last, t))
        last = t
    return wrong


def eclipses(solar, jd):
    wrong, last = [], jd
    for _ in range(2):
        t = eclipse.next_eclipse(last, solar)[1]
        k, first = eclipse.first_k(last, 0.0 if solar else 0.5) - 60.0, None
        while first is None:
            s = eclipse.syzygy(k, solar)
            if s and s[0] > last and (eclipse.classify_solar if solar else eclipse.classify_lunar)(*s):
                first = s[0]
            k += 1.0
        if first != t or not t > last:
            wrong.append((("eclipse", solar), jd, "passed over", last, first, t))
        last = t
    return wrong


EDGES = ([(("pair", a, b, False), t) for a, b, t in (
    ("Mercury", "Venus", 2442432.8), ("Mercury", "Venus", 2448479.8), ("Mercury", "Venus", 2452213.2), ("Mercury", "Venus", 2470471.6), ("Mercury", "Venus", 2477095.5),
    ("Mercury", "Mars", 2443021.0), ("Mercury", "Mars", 2461944.0), ("Mercury", "Saturn", 2439219.0), ("Mercury", "Saturn", 2450897.1), ("Mercury", "Uranus", 2446057.2),
    ("Mercury", "Uranus", 2485198.0), ("Mercury", "Neptune", 2426597.4), ("Mercury", "Neptune", 2446037.1), ("Mercury", "Pluto", 2427613.9), ("Mercury", "Pluto", 2484503.5))]
    + [(("pair", "Mercury", b, True), t) for b, t in (("Saturn", 2431436.5), ("Pluto", 2424136.2), ("Pluto", 2481057.7))]
    + [(("ingress", p), t) for p, t in (
        *(("Mercury", t) for t in (2314520.2, 2389976.3, 2440590.8, 2520460.0, 2540851.4, 2578256.1, 2578713.3)), *(("Mars", t) for t in (2370226.2, 2437336.6)),
        ("Jupiter", 2354202.5), ("Uranus", 2327486.2), ("Uranus", 2483110.0), ("Uranus", 2496413.0), ("Pluto", 2387244.5))])


def jobs(n):
    rng, out = random.Random(20261221), []
    for what, t in EDGES:
        step = transit.SPAN[what[1]][0] if what[0] == "ingress" else 5.0
        out += [(what, t - 2.0 * step - k * step / 4.0) for k in range(4)]
    bodies = ("Sun", "Moon", *PLANETS[:5])
    kinds = ([("ingress", b) for b in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter")] + [("station", b) for b in PLANETS[:5]] + [("retrograde", b) for b in ("Mercury", "Mars")]
             + [("elongation", b) for b in PLANETS[:2]] + [("conjunction", b) for b in PLANETS[:4]] + [("opposition", b) for b in PLANETS[2:4]]
             + [("phase", p) for p in phase.TARGET] + [("season", s) for s in event.SEASONS] + [("eclipse", s) for s in (True, False)] * 3
             + [("pair", a, b, False) for k, a in enumerate(bodies) for b in bodies[k + 1:]]
             + [("pair", a, b, True) for k, a in enumerate(bodies) for b in bodies[k + 1:] if not (a == "Sun" and b in PLANETS[:2]) and (a, b) != ("Mercury", "Venus")])
    for k in range(n):
        what = kinds[k % len(kinds)]
        out.append((what, rng.uniform(-1.0e7, 1.0e7) if what[0] == "eclipse" else rng.uniform(2159000.0, 2744000.0)))      # an eclipse's formulas reach further
    return out


def main(argv):
    todo = jobs(int(argv[1]) if len(argv) > 1 else 148)
    with ProcessPoolExecutor(int(argv[2]) if len(argv) > 2 else min(14, os.cpu_count() or 1)) as pool:
        wrong = [w for got in pool.map(ask, todo, chunksize=1) for w in got]
    for w in wrong[:20]:
        print("  WRONG", *w)
    print(f"first: {len(todo)} dates, {len(EDGES)} of them pairs of events in one step from four places each, {2 * len(todo)} events asked for; {len(wrong)} wrong")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
