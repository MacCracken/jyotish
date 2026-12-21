"""The sky gate (ADR 003): the port's apparent places against JPL's DE440.

    python3 -I -B scripts/oracle/sky.py --check .      # the gate: build the bundle's program, ask it 11,318 places, hold them to BOUNDS
    python3 -I -B scripts/oracle/sky.py --self-test    # the judge catches each kind of slip it is for

Every body on the dates of probe P7: 920 over 1950–2050, 3,638 for the Moon, and Pluto's within 1992–2026, the span his accuracy is
documented for. Two places are left out, a planet within 0.3° of the Sun's centre, where the deflection formula says nothing.

The reference is DE440 itself (de440s.bsp, at its pinned hash) by the formulas of 1.1.0's kernel reader, as P7 has them, which agree with
Horizons to 0.12 mas: light-time, the Sun's deflection, the aberration of the Earth's barycentric velocity, and the IAU 2006 mean ecliptic
of date. It owes nothing to the port or to its models but those formulas' names. The port's places have nutation; it is taken off by P7's
own IAU 2000B, so no convention is left between the two, and what remains is the theories'.

BOUNDS were fixed at M4 from what the port gave then, rounded up in the last place shown. They are never raised: a change that needs more
is an error, or a decision of the maintainer's.
"""
import math
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BODY = {"sun": 0, "moon": 1, "mercury": 2, "venus": 3, "mars": 4, "jupiter": 5, "saturn": 6, "uranus": 7, "neptune": 8, "pluto": 9}
PLUTO = 2448622.5, 2461406.5
# body: (dates, rms, max), the last two in arcseconds, of Δλ cos β and Δβ together
BOUNDS = {"sun": (920, 0.036, 0.121), "moon": (3638, 0.018, 0.103), "mercury": (920, 0.038, 0.134), "venus": (919, 0.051, 0.230),
          "mars": (920, 0.046, 0.266), "jupiter": (920, 0.013, 0.037), "saturn": (920, 0.009, 0.041),
          "uranus": (920, 0.192, 0.665), "neptune": (919, 0.062, 0.126), "pluto": (322, 0.298, 1.013)}


def judge(residuals):
    """The problems of {body: [(Δλ cos β, Δβ)]}, and the table's lines."""
    problems, lines = [], []
    for name, (n, rms, most) in BOUNDS.items():
        flat = [x for pair in residuals.get(name, ()) for x in pair]
        if len(flat) != 2 * n:
            problems.append(f"{name}: {len(flat) // 2} places of {n}")
        if not flat or not all(map(math.isfinite, flat)):
            problems.append(f"{name}: a place that is no number, or none")
            continue
        r, m = math.sqrt(math.fsum(x * x for x in flat) / len(flat)), max(map(abs, flat))
        if r > rms:
            problems.append(f"{name}: rms {r:.4f}″ past {rms}″")
        if m > most:
            problems.append(f"{name}: max {m:.4f}″ past {most}″")
        lines.append(f"  {name:8} {len(flat) // 2:5} dates  {r:.4f} rms (bound {rms:.3f})  {m:.4f} max (bound {most:.3f})")
    problems += [f"{name}: no bound" for name in residuals if name not in BOUNDS]
    return problems, lines


def self_test():
    global BOUNDS
    kept, BOUNDS = BOUNDS, {"mars": (4, 0.05, 0.10)}
    good = [(0.05, -0.05), (0.04, 0.05), (-0.05, 0.05), (0.05, 0.05)]
    cases = [("a good table", {"mars": good}, 0), ("a rms past its bound", {"mars": [(0.06, 0.06)] * 4}, 1), ("a max past its bound", {"mars": good[:3] + [(0.0, 0.101)]}, 2),
             ("a date missing", {"mars": good[:3]}, 1), ("a NaN", {"mars": good[:3] + [(math.nan, 0.0)]}, 1), ("no places at all", {}, 2), ("a body with no bound", {"mars": good, "ceres": good}, 1)]
    wrong = [what for what, got, want in cases if len(judge(got)[0]) != want]
    BOUNDS = kept
    if set(BOUNDS) != set(BODY):
        wrong.append("a body without a bound in BOUNDS")
    print(f"sky --self-test: {len(cases)} cases, {len(wrong)} wrong" + "".join(f"\n  {w}" for w in wrong))
    return 1 if wrong else 0


def port_places(asked):
    """[(λ, β, au)] of [(body, JD)], by the bundle, built and run on this host."""
    work = ROOT / "build" / "sky"
    work.mkdir(parents=True, exist_ok=True)
    (work / "out.bin").unlink(missing_ok=True)
    (work / "in.bin").write_bytes(b"".join(struct.pack("<qd", BODY[name], jd) for name, jd in asked))
    for cmd in (["cyrius", "build", "scripts/oracle/sky.cyr", "build/sky/sky"], ["build/sky/sky"]):
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"sky: {' '.join(cmd)}: exit {r.returncode}\n{(r.stdout + r.stderr)[-2000:]}")
    raw = (work / "out.bin").read_bytes()
    if len(raw) != 24 * len(asked):
        raise SystemExit(f"sky: {len(raw)} bytes for {len(asked)} places")
    return list(struct.iter_unpack("<3d", raw))


def check():
    sys.argv = ["p7_accuracy.py", str(ROOT)]
    sys.path.insert(0, str(HERE.parent / "probes"))
    import p7_accuracy as P7
    asked = [(name, r[0]) for name in BODY for r in P7.horizons(name)
             if r[0] not in P7.behind_the_sun(name) and (name != "pluto" or PLUTO[0] <= r[0] <= PLUTO[1])]
    residuals = {}
    for (name, jd), (lon, lat, _) in zip(asked, port_places(asked)):
        x, y, _ = P7.sph(P7.mv(P7.icrs_to_ecl(jd), P7.direction(P7.KERNEL[name], jd)))
        mean = lon - P7.nutation(jd)[0] / 3600
        residuals.setdefault(name, []).append((P7.wrap(mean - x) * math.cos(y * P7.DEG) * 3600, (lat - y) * 3600))
    problems, lines = judge(residuals)
    print("apparent places against DE440, arcsec:")
    print("\n".join(lines + [f"  {p}" for p in problems]))
    print(f"sky: {len(asked)} places of {len(BODY)} bodies, {len(problems)} past their bounds")
    return 1 if problems else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(self_test())
    if len(sys.argv) != 3 or sys.argv[1] != "--check" or Path(sys.argv[2]).resolve() != ROOT:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        sys.exit(2)
    sys.exit(check())
