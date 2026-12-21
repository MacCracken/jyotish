"""Whether rise_set_transit says rightly that an event is on the day or not: the altitude at the moment, every five minutes of the day, without its interpolation.

    python3 -I -B scripts/oracle/truth/presence.py [rows [workers]]      # exit 1 on a wrong presence

A day is left out where the altitude's turning point is within 0.0005° of the horizon, or an event within 2e-6 day of midnight: the model cannot be asked there.
On half of the days the place is chosen so that the body's highest or lowest is within 0.01° of the horizon, where a stay of it takes minutes (ADR 002 A23).
"""
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from model import calendar, coords, delta_t, riseset  # noqa: E402
from model.num import asin, clamp, cos, sin  # noqa: E402


NEAR = 5e-4                                                               # degrees: what the interpolation may move an altitude by


def day(args):
    body, y, m, d, lat, lon = args
    jd0 = calendar.gregorian_to_jd(y, m, d, 0, 0, 0.0)
    dt = delta_t.delta_t_jd(jd0) / 86400.0

    def place(ut):
        ra, dec, h0 = riseset.equatorial_place(body, jd0 + (ut + dt))
        h = coords.normalize_degrees(calendar.gmst_degrees(jd0) + calendar.GMST[1] * ut + lon - ra)
        return h - 360.0 if h > 180.0 else h, dec, h0
    if not isinstance(lat, float):                                        # a place where the body's highest or lowest is `off` from the horizon
        upper, off = lat
        ut = 0.5
        for _ in range(4):
            ut -= place(ut)[0] / 361.0 if upper else coords.normalize_degrees(place(ut)[0]) / 361.0 - 0.5
        _, dec, h0 = place(ut)
        lat = min(((dec + n * (90.0 - h0 - off) if upper else n * (90.0 + h0 + off) - dec) for n in (1.0, -1.0)), key=abs)
        if not 0.0 <= ut < 1.0 or abs(lat) > 89.9:
            return None
        args = (body, y, m, d, lat, lon)
    phi = coords.deg_to_rad(lat)

    def at(ut):
        h, dec, h0 = place(ut)
        alt = asin(clamp(sin(phi) * sin(coords.deg_to_rad(dec)) + cos(phi) * cos(coords.deg_to_rad(dec)) * cos(coords.deg_to_rad(h)), -1.0, 1.0))
        return ut, coords.rad_to_deg(alt) - h0, h
    seen = [at(k / 288.0) for k in range(-1, 290)]
    rows = [seen[0]]
    for a, b, c in zip(seen, seen[1:], seen[2:]):
        if abs(b[1]) < 0.1 and (b[1] - a[1]) * (c[1] - b[1]) < 0:         # it turns by the horizon: the turn itself, by a ternary search
            lo, hi, up = a[0], c[0], b[1] > a[1]
            while hi - lo > 1e-6:
                p, q = at(lo + (hi - lo) / 3.0), at(hi - (hi - lo) / 3.0)
                lo, hi = (lo, q[0]) if (p[1] > q[1]) == up else (p[0], hi)
            turn = at(0.5 * (lo + hi))
            if abs(turn[1]) < NEAR:
                return None
            rows.append(turn)
        rows.append(b)
    rows = sorted(r for r in rows if 0.0 <= r[0] <= 1.0)
    f = [r[1] for r in rows]
    if min(abs(f[0]), abs(f[-1])) < NEAR:
        return None
    want = (any(a < 0.0 <= b for a, b in zip(f, f[1:])), any(a[2] < 0.0 <= b[2] and b[2] - a[2] < 90 for a, b in zip(rows, rows[1:])), any(a >= 0.0 > b for a, b in zip(f, f[1:])))
    got = riseset.rise_set_transit(body, y, m, d, lat, lon)
    near_midnight = any(g is not None and min(g - jd0, jd0 + 1.0 - g) < 2e-6 for g in got)
    return None if near_midnight else (want == tuple(g is not None for g in got), args, want, got)


def main(argv):
    rng, jobs = random.Random(20261220), []
    for n in range(int(argv[1]) if len(argv) > 1 else 600):
        body = rng.choice(("Sun", "Moon", "Moon", "Venus"))
        lat = rng.choice((rng.uniform(-89.0, 89.0), rng.choice((-1, 1)) * rng.uniform(60.0, 72.0)))
        if n % 2:
            lat = (rng.random() < 0.5, rng.choice((-1.0, 1.0)) * 10.0 ** rng.uniform(-3.2, -2.0))
        jobs.append((body, rng.randrange(1600, 2400), rng.randrange(1, 13), rng.randrange(1, 29), lat, rng.uniform(-180.0, 180.0)))
    with ProcessPoolExecutor(int(argv[2]) if len(argv) > 2 else min(12, os.cpu_count() or 1)) as pool:
        got = [g for g in pool.map(day, jobs, chunksize=4)]
    told = [g for g in got if g]
    wrong, absent = [g for g in told if not g[0]], sum(not w for g in told for w in g[2])
    for g in wrong[:10]:
        print("  WRONG", *g[1:])
    print(f"presence: {len(told)} days, {3 * len(told)} events asked for, {absent} of them not on the day; {len(wrong)} wrong; {len(got) - len(told)} days left out")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
