"""Probe P4 and the truth gate: the model of every function against its exact value (ADR 003, port plan §3.1).

    python3 -I -B scripts/oracle/truth_check.py .                  # every case; exit 1 if a row is past K
    python3 -I -B scripts/oracle/truth_check.py . --rows 200       # fewer or more rows a case (default 1200, by cost)
    python3 -I -B scripts/oracle/truth_check.py . --only house     # the cases whose names hold this
    python3 -I -B scripts/oracle/truth_check.py . --worst          # each case's worst arguments too
    python3 -I -B scripts/oracle/truth_check.py . --old            # 1.1.0's own formulas, where the port's differ

A row's figure is |model − exact| / (1 ulp of the exact value + the input spread), the spread being how far the exact value moves when each input moves by half
an ulp, summed over the inputs. A vector is measured as a vector and a direction on the sphere, since their axes are a convention. An angle is a point of the
circle, so its ulp is never finer than that of half a turn. A search's result may also be off by the tolerance it documents, which a case gives in `tol`: the
figure then counts what is past it. ADR 003 fixes the largest figure allowed, K. (falak 2.0.1's truth_check.py, adapted.)
"""
import argparse
import math
import os
import random
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from model.num import JyotishError  # noqa: E402
from truth import cases as C  # noqa: E402
from truth import real as T  # noqa: E402

K = 16.0
CASES = {c.name: c for c in C.CASES}
TURN = {"g": 360, "h": 24}


def as_list(x):
    return list(x) if isinstance(x, (list, tuple)) else [x]


def unit_vector(lon, lat):
    d = T.pi() / 180
    a, b = T.Real(lon) * d, T.Real(lat) * d
    return [T.cos(b) * T.cos(a), T.cos(b) * T.sin(a), T.sin(b)]


def gap(kind, a, b):
    """|a − b| as a Real; an angle's modulo a turn, a vector's as a vector, a direction's on the sphere in degrees."""
    if kind == "v":
        return T.norm([T.Real(x) - T.Real(y) for x, y in zip(a, b)])
    if kind == "p":
        return 2 * T.asin(T.norm([x - y for x, y in zip(unit_vector(*a), unit_vector(*b))]) / 2) * 180 / T.pi()
    d = T.Real(a) - T.Real(b)
    if kind == "a":
        d = T.wrap(d)
    elif kind in TURN:
        turn = T.Real(TURN[kind])
        d = T.mod(d + turn / 2, turn) - turn / 2
    return abs(d)


def unit(kind, value):
    """One ulp of a result: of a vector's length, of a direction's half turn, and of an angle no finer than half a turn's."""
    if kind == "v":
        return math.ulp(float(T.norm([T.Real(x) for x in value])))
    if kind == "p":
        return math.ulp(180.0)
    if kind == "a":
        return math.ulp(math.pi)
    if kind in TURN:
        return math.ulp(TURN[kind] / 2.0)
    return math.ulp(float(value))


def group(kinds, values):
    """The outputs with each vector's three components as one, and each direction's two."""
    out, k = [], 0
    while k < len(values):
        n = {"v": 3, "p": 2}.get(kinds[k], 1)
        out.append((kinds[k], list(values[k:k + n]) if n > 1 else values[k]))
        k += n
    return out


def outputs(case, args, model):
    """(the model's outputs, their kinds one an output), or the error it gives."""
    try:
        got = as_list(model(*args))
    except JyotishError as e:
        return f"error {e.kind}"
    return got, case.kinds[1:] * len(got) if case.kinds[0] == "*" else case.kinds


def measure(case, args, got, kinds):
    """(the exact outputs, grouped; the input spread of each), or why the row has none."""
    ctx = [case.prepare(*args)] if case.prepare else []

    def truth(values):
        out = as_list(case.truth(*values, *ctx))
        if len(out) != len(got):
            raise ArithmeticError(f"outputs {len(got)} and {len(out)}")
        return [v for _, v in group(kinds, out)]
    with T.holding(None) as held:
        exact = truth(args)
        count = held["count"]
    pairs = [k for k, _ in group(kinds, got)]
    spread = [T.Real(0) for _ in pairs]

    def add(at):
        """Adds what one quantity's half ulp moves: up, or down for an output that is not defined there."""
        left = [k for k, kind in enumerate(pairs) if kind != "s" and exact[k] is not None]
        for sign in (1, -1):
            if not left:
                return
            try:
                other = at(sign)
            except ArithmeticError:
                continue
            undone = []
            for k in left:
                move = gap(pairs[k], other[k], exact[k]) if other[k] is not None else None
                if move is None or move.is_nan():
                    undone.append(k)
                else:
                    spread[k] = spread[k] + move
            left = undone
    for n, x in enumerate(args):
        if isinstance(x, float) and x != 0.0 and not case.tol:
            half = T.Real(math.ulp(x)) / 2
            add(lambda sign, n=n, x=x, half=half: truth((*args[:n], T.Real(x) + sign * half, *args[n + 1:])))
    for n in range(count):
        def held_at(sign, n=n):
            with T.holding((n, sign)):
                return truth(args)
        add(held_at)
    return exact, spread


def compare(case, got, kinds, exact, spread):
    """(worst figure, its output's index, the error there, the exact value there), or what differs outright."""
    worst = (-1.0, 0, 0.0, 0.0)
    for k, (kind, g) in enumerate(group(kinds, got)):
        value = exact[k]
        if (value is None) != (g is None):
            return f"presence of output {k}: {g!r} and {value!r}"
        if kind == "s" and value != g:
            return f"state {g} and {value}"
        if kind == "s" or value is None:
            continue
        if kind not in "vp" and (value.is_nan() or math.isnan(g)):
            if value.is_nan() != math.isnan(g):
                return f"NaN in output {k}: {g!r} and {float(value)!r}"
            continue
        err = gap(kind, g, value)
        if case.tol:
            over = err - T.Real(case.tol[k])
            err = over if over > 0 else T.Real(0)
        f = float(err / (T.Real(unit(kind, value)) + spread[k]))
        if not f <= worst[0]:
            worst = (f, k, float(err), float(T.norm(value) if kind == "v" else value[1] if kind == "p" else value))
    return worst


def figure(case, args, model):
    """compare's answer for one row, or the error that the model gives."""
    out = outputs(case, args, model)
    if isinstance(out, str):
        return out
    with T.wide_range():
        return compare(case, *out, *measure(case, args, *out))


def job(name, seed, n, old):
    case, began = CASES[name], time.process_time()
    rng = random.Random(zlib.crc32(name.encode()) * 1000 + seed)
    model = case.old if old else case.model
    out, refused = [], {}
    rows = [tuple(e) for e in case.edges] if seed == 0 else []
    for _ in range(n):
        rows.append(tuple(case.sample(rng)))
    for args in rows:
        try:
            f = figure(case, args, model)
        except ArithmeticError as e:
            f = f"the truth failed: {e}"
        if isinstance(f, str):
            refused.setdefault(f, []).append(args)
        else:
            out.append((*f, args))
    out.sort(key=lambda r: -r[0])
    return name, [r[0] for r in out], out[:3], {k: (len(v), v[0]) for k, v in refused.items()}, time.process_time() - began


def main(argv):
    p = argparse.ArgumentParser(prog="truth_check.py")
    p.add_argument("root")
    p.add_argument("--rows", type=int, default=1200)
    p.add_argument("--least", type=int, default=24)
    p.add_argument("--only", default="")
    p.add_argument("--worst", action="store_true")
    p.add_argument("--old", action="store_true")
    p.add_argument("--times", action="store_true")
    p.add_argument("--workers", type=int, default=max(2, (os.cpu_count() or 4) - 2))
    a = p.parse_args(argv[1:])
    names = [c.name for c in C.CASES if a.only in c.name and (not a.old or c.old)]
    jobs = []
    for name in names:
        n = max(a.least, a.rows // CASES[name].cost)
        parts = max(1, min(12, n * CASES[name].cost // 250))
        jobs += [(name, s, n // parts, a.old) for s in range(parts)]
    jobs.sort(key=lambda j: -CASES[j[0]].cost)
    got, spent = {n: ([], [], {}) for n in names}, dict.fromkeys(names, 0.0)
    with ProcessPoolExecutor(a.workers) as pool:
        for name, figures, worst, refused, cpu in pool.map(job, *zip(*jobs)):
            spent[name] += cpu
            got[name][0].extend(figures)
            got[name][1].extend(worst)
            for k, (n, ex) in refused.items():
                got[name][2][k] = (got[name][2].get(k, (0, ex))[0] + n, ex)
    bad = rows = 0
    print(f"{'case':44} {'rows':>6} {'median':>7} {'99 %':>8} {'worst':>9}  worst output, its error and value")
    for name in names:
        figures, worst, refused = got[name]
        figures.sort()
        worst.sort(key=lambda r: -r[0])
        rows += len(figures)
        odd = {k: v for k, v in refused.items() if not k.startswith("error")}
        if not figures:
            print(f"{name:44} no rows: {refused}")
            bad += 1
            continue
        w = worst[0]
        flag = " *" if K and w[0] > K or odd else ""
        bad += bool(flag)
        print(f"{name:44} {len(figures):6} {figures[len(figures) // 2]:7.2f} {figures[int(0.99 * (len(figures) - 1))]:8.2f} {w[0]:9.3g}  "
              f"[{w[1]}] {w[2]:.2e} of {w[3]:.4g}{flag}")
        for k, (n, ex) in sorted(refused.items()):
            if not k.startswith("error") or a.worst:
                print(f"      {n} rows: {k}" + (f"  {ex}" if a.worst or not k.startswith("error") else ""))
        if a.worst:
            for r in worst[:2]:
                print(f"      {r[0]:.3g} at {r[4]}")
    if a.times:
        print("CPU seconds: " + ", ".join(f"{n} {s:.1f}" for n, s in sorted(spent.items(), key=lambda x: -x[1])[:20]))
    print(f"truth_check: {len(names)} cases, {rows} rows, {bad} past the bound" + (f" K = {K}" if K else " (K is not fixed yet)"))
    return 1 if K and bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
