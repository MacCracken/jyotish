"""Probe P3, the tables: 1.1.0's series against their publishers' files, term by term (port plan §6; D5, ADR 006).

    python3 -I -B scripts/oracle/theories.py --check .      # every term, its place and its value, and the authors' own check values
    python3 -I -B scripts/oracle/theories.py --measure .    # also: how far each truncation is from its full theory (gcc; minutes)

VSOP87D, TOP2013 and ELP/MPP02 come from the files of published.py, IAU 2000A and 2000B from ERFA's C, and the observed TT − UT1 from the
USNO. For each table this asks:
- is every term one of the source's, with the source's numbers, rounded once to binary64?
- are the terms kept exactly the largest, by the ranking 1.1.0's generator documents, and in the order it documents?
- does this reading of the source give the authors' own check values? (TOP2013.ctl; ELPMPP02.for's five dates of the LLR fit)
ELP/MPP02's amplitudes and arguments are computed from the constants in ELPMPP02.for: here exactly, as rationals, and rounded once.

The readers (`vsop87d`, `top2013`, `elpmpp02`, `iau2000a`, `iau2000b`, `observed`) are what gen.py writes the port's tables from (M2, M3).
"""
import concurrent.futures
import ctypes as C
import functools
import math
import os
import re
import subprocess
import sys
from fractions import Fraction as Q
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mpfr_ref as M  # noqa: E402
import published as P  # noqa: E402
import rustsrc as R  # noqa: E402

ROOT = HERE.parents[1]
ARCSEC = math.pi / 648000.0
VSOP = {"mer": "mercury", "ven": "venus", "ear": "earth", "mar": "mars", "jup": "jupiter", "sat": "saturn", "ura": "uranus", "nep": "neptune"}
TOP = {5: "jupiter", 6: "saturn", 7: "uranus", 8: "neptune", 9: "pluto"}
WORKERS = max(1, (os.cpu_count() or 1) // 3)


def _atan_inverse(n):
    x = term = Q(1, n)
    total, k = Q(0), 0
    while term > Q(1, 10 ** 60):
        total += (-1) ** k * term / (2 * k + 1)
        term, k = term * x * x, k + 1
    return total


PI = 4 * (4 * _atan_inverse(5) - _atan_inverse(239))          # Machin
PI = Q(round(PI * 10 ** 55), 10 ** 55)


# ── the readers ─────────────────────────────────────────────────────────────────────────────────────────────────────

@functools.cache
def vsop87d(abbr):
    """{"L0": [(A, B, C)], …}: a term is A cos(B + C τ), τ in thousands of Julian years from J2000.0; the decimals as printed."""
    out, cur = {}, None
    for line in P.text(f"VSOP87D.{abbr}").splitlines():
        if line.startswith(" VSOP87"):
            m = re.search(r"VERSION D4\s+(\w+)\s+VARIABLE (\d) \(LBR\)\s+\*T\*\*(\d)\s+(\d+) TERMS?\b", line)
            cur, want = out.setdefault(f"{'LBR'[int(m[2]) - 1]}{m[3]}", []), int(m[4])
            out.setdefault("counts", []).append((cur, want))
        elif line.strip():
            cur.append(tuple(line[-52:].split()[-3:]))
    for rows, want in out.pop("counts"):
        if len(rows) != want:
            raise ValueError(f"VSOP87D.{abbr}: {len(rows)} terms of {want}")
    return out


@functools.cache
def top2013_freq():
    """The five mean motions, rad per thousand years, from TOP2013.f."""
    body = P.one(r"data freq/(.*?)/", P.text("TOP2013.f"), re.S)
    got = [P.number(x) for x in re.findall(r"[-+]?\d\.\d+[dD][-+]?\d+", body)]
    if len(got) != 5:
        raise ValueError(got)
    return dict(zip(TOP, got))


@functools.cache
def top2013():
    """{planet: [(variable 1–6, power, k, C, S)]} in the file's order, the decimals as printed. λ's secular term is left out, as TOP2013.f
    does: it is the mean motion."""
    out = {p: [] for p in TOP}
    left = 0
    for line in P.text("TOP2013.dat").splitlines():
        if line.startswith(" TOP2013"):
            if left:
                raise ValueError("a short series in TOP2013.dat")
            planet, var, power, left = int(line[21:23]), int(line[35:37]), int(line[44:46]), int(line[48:54])
            continue
        k, c, s = int(line[1:9]), line[9:31].strip() + "e" + line[32:35], line[35:57].strip() + "e" + line[58:61]
        left -= 1
        if (var, power, k) == (2, 1, 0):
            if Q(c) != Q(top2013_freq()[planet]):
                raise ValueError(f"planet {planet}: the secular term is not the mean motion")
            continue
        out[planet].append((var, power, k, c.replace("+", ""), s.replace("+", "")))
    return out


def _fortran():
    """ELPMPP02.for's subroutine INITIAL, its comments gone and its continued lines joined."""
    text = P.text("ELPMPP02.for")
    text = text[text.index("subroutine INITIAL"):]
    text = text[:re.search(r"^\s{6}end\s*$", text, re.M).start()]
    lines = []
    for line in text.splitlines():
        if line[:1] in "!cC*" and line[:1]:
            continue
        line = line.split("!")[0].rstrip()
        if line[:6].strip() == "&":
            lines[-1] += " " + line[6:].strip()
        elif line.strip():
            lines.append(line.strip())
    return lines


@functools.cache
def elp_constants():
    """The constants of ELP/MPP02(LLR), exact: the assignments of INITIAL evaluated as rationals, icor = 0."""
    env, branch = {}, "both"
    num = lambda t: Q(re.sub(r"[dD]", "e", t))  # noqa: E731

    def value(expr):
        expr = re.sub(r"DMS\(([^,]*),([^,]*),(.*)\)$", r"((\1)+(\2)/60+(\3)/3600)*deg", expr.replace(" ", ""))
        toks = re.findall(r"\d+\.?\d*(?:[dD][-+]?\d+)?|[A-Za-z]\w*(?:\(\d,\d\)|\(\d\))?|[-+*/()]", expr)
        if "".join(toks) != expr:
            raise ValueError(expr)
        code = "".join(f"N('{t}')" if t[0].isdigit() else t if t in "+-*/()" else f"E['{t.lower()}']" for t in toks)
        return eval(code, {"__builtins__": {}}, {"N": num, "E": env})     # numbers, names of env and + - * / ( ) only, by the line above
    env["cpi"] = PI                                            # the Fortran's 3.141592653589793 is this, cut
    env["rad"], env["deg"] = 648000 / PI, PI / 180
    for line in _fortran():
        low = line.lower().replace(" ", "")
        if low.startswith("databp/"):
            v = [num(x) for x in re.findall(r"[-+]?\d*\.\d+(?:[dD][-+]?\d+)?", line)]
            env.update({f"bp({i + 1},{j + 1})": v[5 * j + i] for j in range(2) for i in range(5)})
        elif low == "if(k.eq.0)then":
            branch = "llr"
        elif low == "if(icor.eq.1)then":
            branch = "de405"
        elif low == "else":
            branch = "de405"
        elif low == "endif":
            branch = "both"
        elif branch != "de405" and (m := re.match(r"([A-Za-z]\w*(?:\(\d,\d\)|\(\d\))?)\s*=\s*(.*)$", line)) and m[1].lower() not in ("k", "cpi"):
            if m[1].lower() == "zeta(0)":
                break
            env[m[1].lower()] = value(m[2])
        elif low.startswith("doi=0,4"):                        # the Delaunay arguments, as its four lines say
            w, te, pip = [[env[f"w({r},{i})"] for i in range(5)] for r in (1, 2, 3)], [env[f"eart({i})"] for i in range(5)], [env[f"peri({i})"] for i in range(5)]
            for i in range(5):
                env[f"del(1,{i})"], env[f"del(2,{i})"] = w[0][i] - te[i], w[0][i] - w[2][i]
                env[f"del(3,{i})"], env[f"del(4,{i})"] = w[0][i] - w[1][i], te[i] - pip[i]
    return env


def _statement(name):
    """The right side of INITIAL's assignment to a name."""
    return P.one(rf"^{re.escape(name)}\s*=\s*(.*)$", "\n".join(_fortran()), re.M | re.I)


@functools.cache
def elpmpp02():
    """(arguments, W1, {"V": [(power, mult[13], S, C)], "U": …, "R": …}, scale), all exact: a term is t^power (S sin φ + C cos φ), φ = Σ mult · args,
    in arcseconds or km; the arguments are five coefficients each, in radians and centuries."""
    e = elp_constants()
    num = lambda t: Q(re.sub(r"[dD]", "e", t))  # noqa: E731
    plain = lambda name: num(P.one(r"([-+]?\s*\d+\.\d+d0)", _statement(name).split("+D")[0].replace("(", "")).replace(" ", ""))  # noqa: E731
    args = [[e[f"del({r},{i})"] for i in range(5)] for r in (1, 2, 3, 4)] + [[e[f"p({r},0)"], e[f"p({r},1)"], Q(0), Q(0), Q(0)] for r in range(1, 9)]
    w1 = [e[f"w(1,{i})"] for i in range(5)]
    rate = re.fullmatch(r"w\(1,1\)\s*\+\s*\(\s*(\d+\.\d+)d0\s*\+\s*Dprec\)\s*/\s*rad", _statement("zeta(1)"), re.I)
    args.append([w1[0], w1[1] + (Q(rate[1]) + e["dprec"]) / e["rad"], *w1[2:]])
    nu = {}
    for name in ("delnu", "dele", "delg", "delnp", "delep"):
        m = re.fullmatch(r"\(\s*([-+]?\s*\d+\.\d+)d0\s*\+\s*(\w+)\s*\)\s*/\s*rad\s*(/\s*w\(1,1\))?", _statement(name), re.I)
        nu[name] = (Q(m[1].replace(" ", "")) + e[m[2].lower()]) / e["rad"] / (w1[1] if m[3] else 1)
    text = P.text("ELPMPP02.for")
    a405, aelp = (Q(P.one(rf"{n}\s*=\s*(\d+\.\d+)d0", text, re.I)) for n in ("a405", "aelp"))
    out = {}
    for iv, name in enumerate("VUR", 1):
        rows = out[name] = []
        lines = P.text(f"ELP_MAIN.S{iv}").splitlines()
        n = int(lines[0][25:35])
        for line in lines[1:1 + n]:
            mult = tuple(int(line[3 * i:3 * i + 3]) for i in range(4)) + (0,) * 9
            a, b = Q(line[14:27].strip()), [Q(line[27 + 12 * j:39 + 12 * j].strip()) for j in range(5)]
            tgv = b[0] + e["dtasm"] * b[4]
            if iv == 3:
                a -= 2 * a * nu["delnu"] / 3
            a += tgv * (nu["delnp"] - e["am"] * nu["delnu"]) + b[1] * nu["delg"] + b[2] * nu["dele"] + b[3] * nu["delep"]
            rows.append((0, mult, *((Q(0), a) if iv == 3 else (a, Q(0)))))
        lines, k = P.text(f"ELP_PERT.S{iv}").splitlines(), 0
        while k < len(lines) and lines[k].strip():
            n, power = int(lines[k][25:35]), int(lines[k][35:45])
            for line in lines[k + 1:k + 1 + n]:
                mult = tuple(int(line[45 + 3 * i:48 + 3 * i]) for i in range(16))
                if any(mult[13:]):
                    raise ValueError(line)
                rows.append((power, mult[:13], num(line[5:25].strip()), num(line[25:45].strip())))
            k += 1 + n
    return args, w1, out, a405 / aelp


def _c_rows(file, name):
    """The `{…}` rows of a C array in an ERFA source file, as integers."""
    src = P.erfa(file)
    body = src[src.index(f"{name}[] = {{") + len(name) + 6:]
    body = body[:body.index("};")]
    rows = [[Q(x.strip()) for x in r.split(",")] for r in re.findall(r"\{([^{}]*)\}", body)]
    if any(v.denominator != 1 for r in rows for v in r):
        raise ValueError(f"{file}: {name}: an amplitude that is no integer")
    return [[int(v) for v in r] for r in rows]


def iau2000a():
    """(luni-solar rows, planetary rows): the multipliers, then the amplitudes in 0.1 µas, as nut00a.c has them."""
    return _c_rows("nut00a.c", "xls"), _c_rows("nut00a.c", "xpl")


def iau2000b():
    return _c_rows("nut00b.c", "x")


def observed():
    """[(decimal year rounded to six places, TT − UT1)] of the USNO's two files, as 1.1.0 joins them: half-years to 1972.5, then months."""
    out = []
    for line in P.text("historic_deltat.data").splitlines()[2:]:
        f = line.split()
        if len(f) >= 2 and 1955 <= Q(f[0]) < 1973:
            out.append((Q(f[0]), f[1]))
    for line in P.text("deltat.data").splitlines():
        y, m, d, dt = line.split()
        y, m, d = int(y), int(m), int(d)
        if (y, m, d) > (2026, 10, 1):                          # the file grows; 1.1.0's table ends here
            continue
        a = (14 - m) // 12
        jdn = d + (153 * (m + 12 * a - 3) + 2) // 5 + 365 * (y + 4800 - a) + (y + 4800 - a) // 4 - (y + 4800 - a) // 100 + (y + 4800 - a) // 400 - 32045
        out.append((2000 + (Q(2 * jdn - 1, 2) - 2451545) * 4 / 1461, dt))
    return [(Q(round(y * 10 ** 6), 10 ** 6), dt) for y, dt in sorted(out)]


# ── the comparison ──────────────────────────────────────────────────────────────────────────────────────────────────

def same(x, text):
    """1.1.0's value against the source's decimal, or an exact rational, rounded once."""
    return M.bits(x) == M.bits(M.round_exact(text) if isinstance(text, Q) else M.from_decimal(text))


def ordered_part(kept, full):
    """The places in `full` of the rows of `kept`, in order; None if one is missing or out of order."""
    places, at = [], 0
    for row in kept:
        while at < len(full) and not all(map(same, row, full[at])):
            at += 1
        if at == len(full):
            return None
        places.append(at)
        at += 1
    return places


def largest(kept_weights, dropped_weights):
    """Every kept term weighs at least as much as every dropped one."""
    return not dropped_weights or min(kept_weights) >= max(dropped_weights)


def check_vsop(problems):
    total = full_total = 0
    for abbr, name in VSOP.items():
        full = vsop87d(abbr)
        file = f"vsop87/{name}.rs"
        kept = {t[0]: R.table(file, t[0]) for t in R.tables(file) if not t[0].endswith("_SERIES")}
        for var in "LBR":
            inside, outside = [], []
            for k in range(6):
                rows, mine = full.get(f"{var}{k}", []), kept.pop(f"{var}{k}", [])
                places = ordered_part(mine, rows)
                if places is None:
                    problems.append(f"VSOP87D {name} {var}{k}: a term that is not the source's, or out of its order")
                    continue
                total, full_total, chosen = total + len(mine), full_total + len(rows), set(places)
                for n, r in enumerate(rows):
                    (inside if n in chosen else outside).append(abs(float(r[0])) * 0.5 ** k)
            if not largest(inside, outside):
                problems.append(f"VSOP87D {name} {var}: a larger term was dropped than one that was kept")
        if kept:
            problems.append(f"VSOP87D {name}: tables the source has not: {sorted(kept)}")
    return f"VSOP87D: {total:,} of {full_total:,} terms, each the source's, the largest by A/2^k, in its order"


SPAN, TARGET = 0.5, {5: 0.05, 6: 0.05, 7: 0.1, 8: 0.05, 9: 0.5}                    # 1.1.0's generator: its documented budgets
WIDE, WIDE_TARGET = {5: 4.0, 6: 4.0, 7: 4.0, 8: 4.0, 9: 1.0}, {5: 1.0, 6: 2.0, 7: 2.0, 8: 2.0, 9: 10.0}


def top_kept(planet):
    """1.1.0's terms of one planet as (variable, power, k, C, S)."""
    file, out = f"top2013/{TOP[planet]}.rs", []
    terms = iter(R.table(file, "TERMS"))
    for k, n in R.table(file, "ARGS"):
        for _ in range(n):
            c, s, slot = next(terms)
            out.append((slot // 13 + 1, slot % 13, k, c, s))
    return out


def check_top(problems):
    total = full_total = 0
    for p, name in TOP.items():
        full, kept = top2013()[p], top_kept(p)
        source = {(v, a, k): (c, s) for v, a, k, c, s in full}
        if len(source) != len(full):
            problems.append(f"TOP2013 {name}: two terms of one argument")
        bad = [t for t in kept if t[:3] not in source or not (same(t[3], source[t[:3]][0]) and same(t[4], source[t[:3]][1]))]
        if bad:
            problems.append(f"TOP2013 {name}: {len(bad)} terms are not the source's, the first {bad[0]}")
        if [(k, 13 * (v - 1) + a) for v, a, k, _, _ in kept] != sorted({(k, 13 * (v - 1) + a) for v, a, k, _, _ in kept}):
            problems.append(f"TOP2013 {name}: not in the order of k, variable and power")
        a0 = float(source[1, 0, 0][0])
        weigh = lambda v, a, c, s: ((1 / a0 if v == 1 else 1.0 if v == 2 else 2.0) * math.hypot(float(c), float(s))          # noqa: E731
                                    * max(SPAN ** a / TARGET[p], WIDE[p] ** a / WIDE_TARGET[p]))                             # noqa: B023
        chosen = {t[:3] for t in kept}
        inside, outside = [], []
        for v, a, k, c, s in full:
            (inside if (v, a, k) in chosen else outside).append(weigh(v, a, c, s))
        if not largest(inside, outside):
            problems.append(f"TOP2013 {name}: a larger term was dropped than one that was kept")
        theory = [c for c in R.consts(f"top2013/{name}.rs")] if f"top2013/{name}.rs" in R.CODE else None
        assert theory is None
        freq = R.table(f"top2013/{name}.rs", "THEORY")[0]
        if not same(freq, top2013_freq()[p]):
            problems.append(f"TOP2013 {name}: the mean motion")
        total, full_total = total + len(kept), full_total + len(full)
    return f"TOP2013: {total:,} of {full_total:,} terms, each the source's, the largest by its generator's ranking; five mean motions"


def check_elp(problems):
    args, w1, full, _ = elpmpp02()
    angle = Q(0)
    off = []                                                   # how many ulps 1.1.0's computed amplitudes are from the exact ones

    def ulps(x, exact):
        y = M.round_exact(exact)
        off.append(0 if M.bits(x) == M.bits(y) or x == y == 0 else abs(Q(x) - Q(y)) / Q(math.ulp(y)))
        return off[-1]
    for mine, exact in zip([*R.table("elp2000/data.rs", "ARG_POLY"), R.table("elp2000/data.rs", "W1_POLY")], [*args, w1]):
        # l′ is a difference of two angles past 1 rad, so its own ulps say nothing: an angle is held to 1e-15 rad, a rate to 8 ulps.
        if abs(Q(mine[0]) - exact[0]) > Q(1, 10 ** 15) or any(ulps_of(a, b) > 8 for a, b in zip(mine[1:], exact[1:])):
            problems.append(f"ELP/MPP02: an argument's polynomial {mine}")
        angle = max(angle, abs(Q(mine[0]) - exact[0]))
    worst, total = {}, 0
    for name in "VUR":
        off.clear()
        merged = {}
        for power, mult, s, c in full[name]:
            key = power, tuple((j, m) for j, m in enumerate(mult) if m) or ((0, 0),)
            merged.setdefault(key, []).append((s, c))
        inside, outside, seen = [], [], set()
        for power in range(4):
            for pairs, s, c in R.table("elp2000/data.rs", f"{name}{power}"):
                key = power, tuple(map(tuple, pairs))
                if key not in merged or key in seen:
                    problems.append(f"ELP/MPP02 {name}{power}: an argument the source has not, or twice: {pairs}")
                    continue
                seen.add(key)
                parts = merged[key]                            # the main problem's term and a perturbation's may both be there, or one
                fits = [p for p in [parts, *[[x] for x in parts]] if max(ulps_of(s, sum(a for a, _ in p)), ulps_of(c, sum(b for _, b in p))) <= 4]
                if not fits:
                    problems.append(f"ELP/MPP02 {name}{power}: the amplitude of {pairs} is not the source's")
                    continue
                ulps(s, sum(a for a, _ in fits[0]))
                ulps(c, sum(b for _, b in fits[0]))
                total += len(fits[0])
                inside += [math.hypot(float(a), float(b)) * 5.0 ** power for a, b in fits[0]]
                outside += [math.hypot(float(a), float(b)) * 5.0 ** power for a, b in parts if (a, b) not in fits[0]]
        outside += [math.hypot(float(a), float(b)) * 5.0 ** key[0] for key, parts in merged.items() if key not in seen for a, b in parts]
        if not largest(inside, outside):
            problems.append(f"ELP/MPP02 {name}: a larger term was dropped ({max(outside):.3g}) than one that was kept ({min(inside):.3g})")
        worst[name] = max(off)
    return (f"ELP/MPP02: {total:,} of {sum(map(len, full.values())):,} terms, the largest by amplitude · 5^power; 1.1.0's computed amplitudes are within "
            f"{float(max(worst.values())):.1f} ulp of the exact ones, and its angles at J2000.0 within {float(angle):.0e} rad")


def ulps_of(x, exact):
    y = M.round_exact(exact)
    return 0 if x == y else abs(Q(x) - Q(y)) / Q(math.ulp(y)) if y else math.inf


def check_iau(problems):
    ls, pl = iau2000a()
    a = [[[int(x) for x in n], [int(x) for x in v]] for n, v in R.table("nutation/iau2000a/tables.rs", "LUNISOLAR")]
    b = [[[int(x) for x in n], [int(x) for x in v]] for n, v in R.table("nutation/iau2000a/tables.rs", "PLANETARY")]
    # nut00a.c: xls is nl nlp nf nd nom, sp spt cp, ce cet se; xpl is 13 multipliers, sp cp, se ce
    if [n + v for n, v in a] != ls:
        problems.append("IAU 2000A: the luni-solar table")
    if [n + v for n, v in b] != pl:
        problems.append("IAU 2000A: the planetary table")
    if R.table("nutation.rs", "IAU2000B_TERMS") != iau2000b():
        problems.append("IAU 2000B: the table")
    return f"IAU 2000A: {len(a)} luni-solar and {len(b)} planetary terms, and IAU 2000B's {len(iau2000b())}, equal to ERFA's, in its order"


def check_observed(problems):
    mine, theirs = R.table("delta_t/observed.rs", "OBSERVED"), observed()
    if len(mine) != len(theirs) or not all(same(a, y) and same(b, dt) for (a, b), (y, dt) in zip(mine, theirs)):
        problems.append("the observed TT − UT1")
    return f"TT − UT1: {len(mine)} observations, 1955.0 to 2026-10-01, equal to the USNO's"


# ── the port's tables ───────────────────────────────────────────────────────────────────────────────────────────────

# How many terms of L, B and R: the fewest of the largest that stay within 0.1″ of the full theory (0.1″ of the mean radius for R) on 100,000
# dates over 1500–2500, and never fewer than 1.1.0 has (ADR 002 row A10).
VSOP_TERMS = {"mer": (278, 140, 140), "ven": (132, 60, 72), "ear": (217, 22, 121), "mar": (533, 135, 314), "jup": (483, 112, 271), "sat": (763, 234, 448),
              "ura": (523, 131, 397), "nep": (175, 54, 125)}
TOP_TERMS = {5: 3071, 6: 7085, 7: 8063, 8: 3978, 9: 7085}                           # 1.1.0's (D5)
ELP_TERMS = {"V": 1521, "U": 680, "R": 727}                                         # rows of the source, before those of one argument are added


@functools.cache
def port_vsop_rows(abbr):
    """{"L0": [(A, B, C)], …} as printed: the largest terms of a variable by A / 2^power, in the source's order."""
    full, out = vsop87d(abbr), {}
    for var, n in zip("LBR", VSOP_TERMS[abbr]):
        rows = [(abs(Q(a)) / 2 ** k, -k, -i) for k in range(6) for i, (a, _, _) in enumerate(full.get(f"{var}{k}", []))]
        chosen = {(-k, -i) for _, k, i in sorted(rows, reverse=True)[:n]}
        for k in range(6):
            if got := [r for i, r in enumerate(full.get(f"{var}{k}", [])) if (k, i) in chosen]:
                out[f"{var}{k}"] = got
    return out


@functools.cache
def port_vsop(abbr):
    return {name: [tuple(map(M.from_decimal, r)) for r in rows] for name, rows in port_vsop_rows(abbr).items()}


def top_weight(planet):
    """A term's rank, as 1.1.0's generator has it: its size over the documented budget, at 500 years and at the theory's span."""
    a0 = float(next(c for v, a, k, c, _ in top2013()[planet] if (v, a, k) == (1, 0, 0)))
    return lambda v, a, c, s: ((1 / a0 if v == 1 else 1.0 if v == 2 else 2.0) * math.hypot(float(c), float(s))
                               * max(SPAN ** a / TARGET[planet], WIDE[planet] ** a / WIDE_TARGET[planet]))


@functools.cache
def port_top_rows(planet):
    """[(k, [(slot, C, S)])] as printed: slot is 13 · (variable − 1) + power, the arguments ascending."""
    weigh, out = top_weight(planet), {}
    for v, a, k, c, s in sorted(top2013()[planet], key=lambda t: -weigh(t[0], t[1], t[3], t[4]))[:TOP_TERMS[planet]]:
        out.setdefault(k, []).append((13 * (v - 1) + a, c, s))
    return [(k, sorted(out[k])) for k in sorted(out)]


@functools.cache
def port_top(planet):
    """(mean motion, port_top_rows) in binary64."""
    num = M.from_decimal
    return num(top2013_freq()[planet]), [(k, [(slot, num(c), num(s)) for slot, c, s in rows]) for k, rows in port_top_rows(planet)]


@functools.cache
def port_elp_rows():
    """(arguments, W1, {"V0": [(((argument, multiple), …), S, C)], …}, scale), exact: the largest rows by amplitude · 5^power, those of one
    argument added, fewest factors first and then the largest."""
    args, w1, full, scale = elpmpp02()
    out = {}
    for name in "VUR":
        merged = {}
        for power, mult, s, c in sorted(full[name], key=lambda r: -math.hypot(float(r[2]), float(r[3])) * 5.0 ** r[0])[:ELP_TERMS[name]]:
            key = power, tuple((j, m) for j, m in enumerate(mult) if m) or ((0, 0),)
            a, b = merged.get(key, (0, 0))
            merged[key] = a + s, b + c
        for power in range(4):
            rows = [(k, s, c) for (p, k), (s, c) in merged.items() if p == power]
            out[f"{name}{power}"] = sorted(rows, key=lambda r: (len(r[0]), -math.hypot(M.round_exact(r[1]), M.round_exact(r[2]))))
    return args, w1, out, scale


@functools.cache
def port_elp():
    """port_elp_rows in binary64, each number rounded once from the exact value (A9)."""
    num = M.round_exact
    args, w1, rows, scale = port_elp_rows()
    return [list(map(num, a)) for a in args], list(map(num, w1)), {n: [(k, num(s), num(c)) for k, s, c in r] for n, r in rows.items()}, num(scale)


def check_port(problems):
    """The port's tables hold what 1.1.0 has: every VSOP87D term, TOP2013 to the bit, and ELP/MPP02's arguments in its order."""
    more = 0
    for abbr, name in VSOP.items():
        mine, file = port_vsop(abbr), f"vsop87/{name}.rs"
        for t in R.tables(file):
            if not t[0].endswith("_SERIES"):
                rows = {tuple(map(M.bits, r)) for r in mine[t[0]]}
                if missing := [r for r in R.table(file, t[0]) if tuple(map(M.bits, r)) not in rows]:
                    problems.append(f"the port's VSOP87D {name} {t[0]} has not 1.1.0's {missing[:2]}")
        more += sum(map(len, mine.values())) - sum(len(R.table(file, t[0])) for t in R.tables(file) if not t[0].endswith("_SERIES"))
    for p, name in TOP.items():
        mine = [(v // 13 + 1, v % 13, k, c, s) for k, rows in port_top(p)[1] for v, c, s in rows]
        if mine != top_kept(p):
            problems.append(f"the port's TOP2013 {name} is not 1.1.0's")
    mine = port_elp()[2]
    for name, rows in mine.items():
        if [k for k, _, _ in rows] != [tuple(map(tuple, r[0])) for r in R.table("elp2000/data.rs", name)]:
            problems.append(f"the port's ELP/MPP02 {name}: not 1.1.0's arguments in its order")
    total = sum(sum(map(len, port_vsop(a).values())) for a in VSOP)
    return f"the port's tables: VSOP87D {total:,} terms, {more} more than 1.1.0; TOP2013 and ELP/MPP02 with 1.1.0's, the latter's amplitudes exact"


# ── the authors' check values, and the truncations ──────────────────────────────────────────────────────────────────

@functools.cache
def evaluator():
    out = ROOT / "build" / "oracle" / "series.so"
    src = HERE / "series.c"
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["gcc", "-O2", "-ffp-contract=off", "-Wall", "-Wextra", "-shared", "-fPIC", "-o", str(out), str(src), "-lm"], check=True)
    lib = C.CDLL(str(out))
    D, I, B = C.POINTER(C.c_double), C.POINTER(C.c_int), C.POINTER(C.c_byte)
    lib.sum_linear.argtypes = [C.c_long, D, D, D, I, I, C.c_long, D, D]
    lib.sum_args.argtypes = [C.c_long, D, D, B, I, C.c_long, D, D, D]
    lib.sum_linear.restype = lib.sum_args.restype = None
    return lib


def _split(dates):
    """The dates cut into a share a worker."""
    n = max(1, -(-len(dates) // WORKERS))
    return [dates[i:i + n] for i in range(0, len(dates), n)]


def _arr(kind, xs):
    return (kind * len(xs))(*xs)


def linear(terms, slots, dates):
    """[[sum of slot s at each date]] for terms (slot, power, frequency, C, S), the dates shared among the workers."""
    if not terms:
        return [[0.0] * len(dates) for _ in range(slots)]
    slot, power, f, c, s = (list(x) for x in zip(*terms))
    cols = _arr(C.c_double, c), _arr(C.c_double, s), _arr(C.c_double, f), _arr(C.c_int, power), _arr(C.c_int, slot)

    def part(t):
        out = (C.c_double * (slots * len(t)))()
        evaluator().sum_linear(len(terms), *cols, len(t), _arr(C.c_double, t), out)
        return [out[k * len(t):(k + 1) * len(t)] for k in range(slots)]
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        parts = list(pool.map(part, _split(dates)))
    return [[x for p in parts for x in p[k]] for k in range(slots)]


def elp_sums(rows, args, dates):
    """ELP's sum of one coordinate at each date (centuries), from rows (power, mult, S, C) in binary64."""
    c, s = _arr(C.c_double, [float(r[3]) for r in rows]), _arr(C.c_double, [float(r[2]) for r in rows])
    mult, power = _arr(C.c_byte, [m for r in rows for m in r[1]]), _arr(C.c_int, [r[0] for r in rows])
    poly = [[float(x) for x in a] for a in args]

    def part(t):
        a = _arr(C.c_double, [math.fmod(p[0] + x * (p[1] + x * (p[2] + x * (p[3] + x * p[4]))), 2 * math.pi) for x in t for p in poly])
        out = (C.c_double * len(t))()
        evaluator().sum_args(len(rows), c, s, mult, power, len(t), _arr(C.c_double, t), a, out)
        return list(out)
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        return [x for p in pool.map(part, _split(dates)) for x in p]


def ellxyz(a, l, k, h, q, p):  # noqa: E741
    """The place from the elliptic variables, by TOP2013's README: Kepler's equation for F = E + ϖ, solved to the last digit."""
    fi, ki = math.sqrt(1 - k * k - h * h), math.sqrt(1 - q * q - p * p)
    f = l
    for _ in range(30):
        f -= (f - k * math.sin(f) + h * math.cos(f) - l) / (1 - k * math.cos(f) - h * math.sin(f))
    cf, sf = math.cos(f), math.sin(f)
    r, im, u = 1 - k * cf - h * sf, k * sf - h * cf, 1 / (1 + fi)
    xc, xs = (cf - k + u * h * im) / r, (sf - h - u * k * im) / r
    m = p * xc - q * xs
    return a * r * (xc - 2 * p * m), a * r * (xs + 2 * q * m), -2 * a * r * ki * m


def top_terms(rows):
    mu = (float(top2013_freq()[5]) - float(top2013_freq()[6])) / 880.0
    return [(v - 1, a, k * mu, float(c), float(s)) for v, a, k, c, s in rows]


def top_places(planet, rows, dates):
    el = linear(top_terms(rows), 6, dates)
    n = float(top2013_freq()[planet])
    el[1] = [math.fmod(x + n * t, 2 * math.pi) for x, t in zip(el[1], dates)]
    return el, [ellxyz(*(e[j] for e in el)) for j in range(len(dates))]


def authors_values(problems):
    """TOP2013.ctl's elements and ecliptic places, and ELPMPP02.for's five places of the Moon."""
    names, blocks, planet = {v.upper(): k for k, v in TOP.items()}, {}, None
    lines = P.text("TOP2013.ctl").splitlines()
    for i, line in enumerate(lines):
        if "EPHEMERIS TOP2013" in line:
            planet = names[line.split()[-1]]
        elif "Julian Date JD" in line:
            blocks.setdefault(planet, []).append((float(line.split()[3]), [float(x) for j in (1, 2) for x in lines[i + j].split()]))
    count, worst = 0, 0.0
    for planet, rows in blocks.items():
        el, xyz = top_places(planet, top2013()[planet], [(jd - 2451545.0) / 365250.0 for jd, _ in rows])
        for j, (_, want) in enumerate(rows):
            for got, w in zip([el[0][j], el[1][j] % (2 * math.pi), *(e[j] for e in el[2:]), *xyz[j]], want[:9]):
                count, worst = count + 1, max(worst, abs(got - w))
    if worst > 1.0e-10 or count != 495:
        problems.append(f"TOP2013.ctl: {count} values, off by up to {worst:.1e}")
    args, w1, full, scale = elpmpp02()
    moon = elp_check_values()
    dates = [(jd - 2451545.0) / 36525.0 for jd, _ in moon]
    v, u, r = ([*elp_sums(full[n], args, dates)] for n in "VUR")
    lw = [float(x) for x in w1]
    p5, q5 = ([float(P.number(P.one(rf"^\s+{c}{i}\s*=\s*([-+]?\s*\d*\.\d+d[-+]?\d+)", P.text("ELPMPP02.for"), re.M | re.I))) for i in range(1, 6)] for c in "pq")
    off = 0.0
    for j, (_, want) in enumerate(moon):
        t = dates[j]
        lon, lat = v[j] * ARCSEC + lw[0] + t * (lw[1] + t * (lw[2] + t * (lw[3] + t * lw[4]))), u[j] * ARCSEC
        d = r[j] * float(scale)
        x = d * math.cos(lat) * math.cos(lon), d * math.cos(lat) * math.sin(lon), d * math.sin(lat)
        pw, qw = (t * sum(c * t ** i for i, c in enumerate(cs)) for cs in (p5, q5))
        ra = 2 * math.sqrt(1 - pw * pw - qw * qw)
        got = ((1 - 2 * pw * pw) * x[0] + 2 * pw * qw * x[1] + pw * ra * x[2], 2 * pw * qw * x[0] + (1 - 2 * qw * qw) * x[1] - qw * ra * x[2],
               -pw * ra * x[0] + qw * ra * x[1] + (1 - 2 * pw * pw - 2 * qw * qw) * x[2])
        off = max(off, *(abs(a - b) for a, b in zip(got, want)))
    if off > 2e-5 or len(moon) != 5:
        problems.append(f"ELP/MPP02's check values: {len(moon)} places, off by up to {off:.1e} km")
    return (f"the authors' values: TOP2013.ctl's {count} elements and places to {worst:.1e} of what it prints to 1e-10; ELP/MPP02's {len(moon)} places of the Moon to "
            f"{off:.1e} km of what its note prints to 1e-5")


def elp_check_values():
    """[(JD, (X, Y, Z) km)]: Table 8 of elpmpp02.pdf, the five dates of the LLR fit."""
    text = P.pdf_text("elpmpp02.pdf").replace("\x00", "-").replace("\u2212", "-")
    flat = re.sub(r"\s+", "", text)
    out = []
    for jd in (2444239.5, 2446239.5, 2448239.5, 2450239.5, 2452239.5):
        m = re.search(rf"JD{jd}\d{{4}}[A-Z][a-z]+\d\d(-?\d+\.\d{{5}})(-?\d+\.\d{{5}})(-?\d+\.\d{{5}})", flat)
        if not m:
            raise ValueError(f"Table 8: no row for {jd}")
        out.append((jd, tuple(map(float, m.groups()))))
    return out


def grid(n, span):
    """n dates over ±span that no period of a series can share: the golden ratio's fractions."""
    g = (math.sqrt(5) - 1) / 2
    return sorted(span * (2 * ((j * g) % 1.0) - 1) for j in range(n))


def measure():
    """The truncations against their full theories over 1500–2500, as 1.1.0's file headers state them."""
    rows = []
    t = grid(6000, 0.5)
    for abbr, name in VSOP.items():
        full, file = vsop87d(abbr), f"vsop87/{name}.rs"
        f = [("LBR".index(n[0]), int(n[1]), float(c), float(a) * math.cos(float(b)), -float(a) * math.sin(float(b))) for n, ts in full.items() for a, b, c in ts]
        k = [("LBR".index(n[0]), int(n[1]), c, a * math.cos(b), -a * math.sin(b)) for n, *_ in R.tables(file) if not n.endswith("_SERIES") for a, b, c in R.table(file, n)]
        a, b = linear(f, 3, t), linear(k, 3, t)
        d = [max(abs(x - y) for x, y in zip(p, q)) for p, q in zip(a, b)]
        rows.append(("VSOP87D", name, f"L {d[0] / ARCSEC:.3f}″, B {d[1] / ARCSEC:.3f}″, R {d[2]:.1e} au", max(d[0], d[1]) / ARCSEC, 0.1))
    for p, name in TOP.items():
        _, a = top_places(p, top2013()[p], grid(3000, 0.5))
        _, b = top_places(p, top_kept(p), grid(3000, 0.5))
        d = max(math.dist(x, y) / math.hypot(*x) for x, y in zip(a, b)) / ARCSEC
        rows.append(("TOP2013", name, f"|Δr|/r {d:.4f}″", d, TARGET[p]))
    args, _, full, _ = elpmpp02()
    t = grid(6000, 5.0)
    for name in "VUR":
        kept = [(n, tuple(dict(map(tuple, k)).get(j, 0) for j in range(13)), s, c) for n in range(4) for k, s, c in R.table("elp2000/data.rs", f"{name}{n}")]
        d = max(abs(x - y) for x, y in zip(elp_sums(full[name], args, t), elp_sums(kept, args, t)))
        rows.append(("ELP/MPP02", {"V": "longitude", "U": "latitude", "R": "distance"}[name], f"{d:.3f}{' km' if name == 'R' else '″'}", d, 0.2 if name == "R" else 0.1))
    return rows


def main(argv):
    if len(argv) != 3 or argv[1] not in ("--check", "--measure"):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    need = [n for n in P.SOURCES if not n.startswith(("horizons_", "meeus_", "SE", "LE", "de440", "py"))]
    if not P.have(*need) or not R.RUST.is_dir():
        print("theories: SKIP the published files or rust-old/ are not here (published.py --fetch .)")
        return 0
    problems = []
    for part in (check_vsop, check_top, check_elp, check_iau, check_observed, check_port, authors_values):
        print("  " + part(problems), flush=True)
    if argv[1] == "--measure":
        for theory, name, text, got, want in measure():
            print(f"  {theory:9} {name:9} {text}  (documented: {want})", flush=True)
            if got > want * 1.005 + (0.02 if name == "distance" else 0.0):
                problems.append(f"{theory} {name}: {got:.4f} from its full theory, past {want}")
    for p in problems:
        print("  PROBLEM " + p)
    print(f"theories {argv[1]}: {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
