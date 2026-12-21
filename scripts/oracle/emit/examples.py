"""docs/examples/*.expected: what each example prints, worked out by the accurate models and printed by Rust's number formats. The gate builds
and runs the examples on the three targets and compares."""
import re

import golden as G
import published as P
import rustsrc as R
from model import apparent as AP
from model import calendar as CA
from model import eclipse as EC
from model import phase as PH
from model import spk as SP


def spaced(name):
    """LunarPhase's Display text, which is its variant's name in words."""
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name)


def a_day():
    jd = CA.gregorian_to_jd(2026, 3, 20, 12, 0, 0.0)
    kind, at, _, _ = EC.next_eclipse(jd, False)
    text = (R.SRC / "eclipse.rs").read_text(encoding="utf-8")
    shown = re.search(rf'Self::{kind} => write!\(f, "([^"]*)"\)', text)[1]
    places = (("Sun:  ", AP.apparent_sun(jd)), ("Moon: ", AP.apparent_moon(jd)), ("Mars: ", AP.apparent_position("Mars", jd)))
    lines = [f"{name}{G.rust_fixed(p[1], 4)} deg" for name, p in places]
    lines += [f"Next lunar eclipse: {shown} at JD {G.rust_fixed(at, 2)}", f"Phase now: {spaced(PH.current_phase(jd))}",
              f"Next full moon: JD {G.rust_fixed(PH.next_phase('FullMoon', jd)[1], 4)}"]
    return "\n".join(lines) + "\n"


def jpl_kernel():
    k = SP.SpkFile((P.DOWNLOADS / "de440s.bsp").read_bytes())
    lines = [f"{s.target} wrt {s.center}: JD {G.rust_fixed(SP.start_jd(s), 1)} to {G.rust_fixed(SP.end_jd(s), 1)}" for s in k.segments]
    state = k.state(301, SP.EARTH, 2460000.5)
    pos, vel = (f"[{', '.join(G.rust_fixed(x, n) for x in v)}]" for v, n in ((state[:3], 3), (state[3:], 6)))
    lines += [f"Moon at {pos} km, moving at {vel} km/s", f"Mars at {G.rust_fixed(k.apparent_position('Mars', 2460000.5)[1], 6)} deg"]
    return "\n".join(lines) + "\n"


FILES = {"docs/examples/a_day.expected": a_day, "docs/examples/jpl_kernel.expected": jpl_kernel}
