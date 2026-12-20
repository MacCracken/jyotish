"""ERFA 2.0.1, built from the pinned release and called through ctypes: a third reference, measured and never gated (ADR 003).

    python3 -I -B scripts/oracle/erfa_ref.py .     # build build/erfa/liberfa.so if needed, run ERFA's own test suite

The release comes from published.py's downloads; it is unpacked and built under build/erfa/, never committed. gcc builds it
at -O2 with -ffp-contract=off, so no fused multiply-add changes its results. ERFA is derived from the IAU's SOFA, and
says it is not SOFA: its results are ERFA's. The builder is falak 2.0.1's.
"""
import concurrent.futures
import ctypes as C
import functools
import os
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import published as P  # noqa: E402

ROOT = HERE.parents[1]
OUT = ROOT / "build" / "erfa"
LIB = OUT / "liberfa.so"
FLAGS = ["-O2", "-ffp-contract=off", "-fPIC", "-w"]


def build():
    """Unpacks and compiles ERFA unless the library is newer than the release, then runs t_erfa_c. Returns the library."""
    release = P.DOWNLOADS / "erfa-2.0.1.tar.xz"
    if LIB.exists() and LIB.stat().st_mtime > release.stat().st_mtime:
        return LIB
    P.text("erfa-2.0.1.tar.xz")                                       # the pinned file, or this raises
    OUT.mkdir(parents=True, exist_ok=True)
    with tarfile.open(release) as tar:
        tar.extractall(OUT, members=[m for m in tar.getmembers() if m.name.startswith("erfa-2.0.1/src/")], filter="data")
    src = OUT / "erfa-2.0.1" / "src"
    files = sorted(p for p in src.glob("*.c") if not p.name.startswith("t_erfa") and p.name != "erfaversion.c")
    obj = OUT / "obj"
    obj.mkdir(exist_ok=True)

    def compile_one(p):
        subprocess.run(["gcc", *FLAGS, "-c", str(p), "-o", str(obj / (p.stem + ".o"))], check=True)
    with concurrent.futures.ThreadPoolExecutor(min(12, os.cpu_count() or 1)) as pool:
        list(pool.map(compile_one, files))
    subprocess.run(["gcc", "-shared", "-o", str(LIB), *sorted(map(str, obj.glob("*.o"))), "-lm"], check=True)
    test = OUT / "t_erfa_c"
    subprocess.run(["gcc", "-O2", "-w", f"-I{src}", "-o", str(test), str(src / "t_erfa_c.c"), str(LIB), "-lm"], check=True)
    run = subprocess.run([str(test)], capture_output=True, text=True, env={**os.environ, "LD_LIBRARY_PATH": str(OUT)})
    if run.returncode != 0 or "validation successful" not in run.stdout:
        LIB.unlink()
        raise RuntimeError(f"ERFA's own tests failed: {run.stdout[-400:]}")
    return LIB


D, I = C.c_double, C.c_int
V = D * 3
MAT = (D * 3) * 3
PD = C.POINTER(D)
SIGNATURES = {"eraNut80": ([D, D, PD, PD], None), "eraNut00a": ([D, D, PD, PD], None), "eraNut00b": ([D, D, PD, PD], None), "eraNut06a": ([D, D, PD, PD], None),
              "eraObl06": ([D, D], D), "eraObl80": ([D, D], D), "eraGmst82": ([D, D], D), "eraGmst06": ([D, D, D, D], D), "eraPmat76": ([D, D, MAT], None),
              "eraPmat06": ([D, D, MAT], None), "eraEcm06": ([D, D, MAT], None), "eraDtdb": ([D, D, D, D, D, D], D), "eraFk5hip": ([MAT, V], None)}


@functools.cache
def lib():
    lib = C.CDLL(str(build()))
    for name, (args, res) in SIGNATURES.items():
        getattr(lib, name).argtypes, getattr(lib, name).restype = args, res
    return lib


def two(jd):
    """A Julian date as ERFA's two parts, J2000 first: the second carries the fraction with every bit it has."""
    return 2451545.0, jd - 2451545.0


def nutation(model, jd):
    """(Δψ, Δε) in radians: model is 80, 00a, 00b or 06a."""
    a, b = D(), D()
    getattr(lib(), f"eraNut{model}")(*two(jd), a, b)
    return a.value, b.value


def call(name, *args):
    """A function of plain numbers."""
    return getattr(lib(), name)(*args)


def matrix(name, jd):
    """Pmat76, Pmat06 (from the ICRS, bias included) or Ecm06 at a date."""
    m = MAT()
    getattr(lib(), f"era{name}")(*two(jd), m)
    return [list(row) for row in m]


def fk5hip():
    m, v = MAT(), V()
    lib().eraFk5hip(m, v)
    return [list(row) for row in m]


def main(argv):
    if len(argv) != 2:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    path = build()
    print(f"erfa_ref: {path.relative_to(ROOT)} built from the pinned release; ERFA's t_erfa_c passes; "
          f"{len(SIGNATURES)} functions bound")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
