"""Records of the oracle's long runs: what each ran on and what it said, so that the gate checks them in seconds.

    python3 -I -B scripts/oracle/records.py --write truth .       # the truth gate in full, the presence check and the first events: 40 minutes on 14 cores
    python3 -I -B scripts/oracle/records.py --write accuracy .    # probe P7, every documented accuracy: two minutes (gcc, the published sources)
    python3 -I -B scripts/oracle/records.py --write primitives .  # probe P2's quick run: ganita against MPFR on three targets, a minute
    python3 -I -B scripts/oracle/records.py --check               # the gate: each record passed, and is of the files as they are
    python3 -I -B scripts/oracle/records.py --self-test

These runs depend on the oracle's own files, and P2's on the vendored ganita that cyrius.lock pins, never on the port's: on the same files they say the same. So they are run when those
files change, and the gate, on every host and in CI, checks that the record is of them. A record is one line of records.txt: the run's
name, the sha256 over its inputs' names and sha256s, and its verdicts. A run that fails, or whose inputs change while it runs, writes
nothing. The published sources are pinned by their sha256 in published.py, which is among the inputs. truth_mutants.py keeps its own
record, mutants.txt, the same way. (The record is falak 2.0.1's mutants.txt, made general.)
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RECORD = HERE / "records.txt"
COMMON = ["mpfr_ref.py", "golden.py", "rustsrc.py", "spec_facts.py", "spec_facts.txt", "published.py", "published.txt", "theories.py", "series.c",
          "constants.py"]
RUNS = {
    # name: (its inputs beside COMMON, as globs under scripts/oracle; [(command, the verdict its output must have)])
    "truth": (["model/*.py", "truth/*.py", "truth_check.py", "../../lib/falak.cyr"],                # model/falak.py reads falak's constants there
              [(["scripts/oracle/truth_check.py", "."], r"^truth_check: [1-9][0-9]* cases, [1-9][0-9]* rows, 0 past the bound K = 16\.0$"),
               (["scripts/oracle/truth/presence.py", "600"], r"^presence: [1-9][0-9]* days, .*; 0 wrong; "),
               (["scripts/oracle/truth/first.py"], r"^first: [1-9][0-9]* dates, .*; 0 wrong$")]),
    "accuracy": (["erfa_ref.py", "../probes/p7_accuracy.py"],
                 [(["scripts/probes/p7_accuracy.py", "."], r"^p7_accuracy: [0-9]* documented claims fail in 1\.1\.0; 0 others fail$")]),
    "primitives": (["cr_verify.py", "../../cyrius.lock"],
                   [(["scripts/oracle/cr_verify.py", "--quick"], r"^cr_verify: [1-9][0-9,]* arguments on each of 3 targets, 0 problems$")]),
}


def files(name):
    """The files a run depends on, in a fixed order."""
    out = set()
    for pattern in RUNS[name][0] + COMMON:
        found = sorted(HERE.glob(pattern)) if "*" in pattern else [HERE / pattern]
        if not found or not all(f.is_file() for f in found):
            raise FileNotFoundError(f"records: {name} needs {pattern}")
        out.update(f.resolve() for f in found)
    return sorted(out)


def digest(name):
    """One sha256 over the names and sha256s of a run's inputs."""
    text = "".join(f"{f.relative_to(ROOT)} {hashlib.sha256(f.read_bytes()).hexdigest()}\n" for f in files(name))
    return hashlib.sha256(text.encode()).hexdigest()


def recorded(text=None):
    """{name: (digest, verdicts)} of records.txt."""
    text = RECORD.read_text(encoding="utf-8") if text is None and RECORD.exists() else text or ""
    out = {}
    for line in text.splitlines():
        if line and not line.startswith("#"):
            name, sha, said = line.split(" ", 2)
            out[name] = (sha, said)
    return out


def check(current, record):
    """(lines to print, problems) of the record against the digests the files have now."""
    lines, problems = [], 0
    for name in RUNS:
        sha, said = record.get(name, ("", "no record"))
        same = sha == current[name]
        problems += not same
        lines.append(f"  {name}: {'of these files' if same else 'NOT of these files: run records.py --write ' + name + ' .'}: {said}")
    return lines, problems


def write(name, root):
    before = digest(name)
    said = []
    for command, verdict in RUNS[name][1]:
        print(f"records: {name}: python3 -I -B {' '.join(command)}", flush=True)
        run = subprocess.run([sys.executable, "-I", "-B", *command], cwd=root, capture_output=True, text=True)
        out = run.stdout + run.stderr
        got = [line for line in out.splitlines() if re.search(verdict, line)]
        if run.returncode != 0 or not got:
            print(out[-3000:])
            print(f"records: {name} failed (exit {run.returncode}): nothing is recorded")
            return 1
        said.append(got[-1].strip())
    if digest(name) != before:
        print(f"records: {name}'s inputs changed while it ran: nothing is recorded")
        return 1
    record = recorded()
    record[name] = (before, " | ".join(said))
    header = "# The oracle's long runs, each with the sha256 of its inputs (scripts/oracle/records.py). Written by --write; never by hand.\n"
    RECORD.write_text(header + "".join(f"{n} {sha} {s}\n" for n, (sha, s) in sorted(record.items())), encoding="utf-8")
    print(f"records: {name} recorded: {' | '.join(said)}")
    return 0


def self_test():
    names = list(RUNS)
    current = {n: f"{k:064x}" for k, n in enumerate(names)}
    good = "".join(f"{n} {current[n]} verdict {n}\n" for n in names)
    assert check(current, recorded(good))[1] == 0
    assert check(current, recorded(good.replace(current[names[0]], "f" * 64)))[1] == 1                    # a file changed since
    assert check(current, recorded("".join(good.splitlines(True)[1:])))[1] == 1                          # a record missing
    assert check(current, recorded(""))[1] == len(names)
    for name in names:
        assert len(files(name)) > len(COMMON) and digest(name) == digest(name)
    print(f"records --self-test: ok ({4 + len(names)} cases)")
    return 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if argv[1:] == ["--check"]:
        lines, problems = check({n: digest(n) for n in RUNS}, recorded())
        print("\n".join(lines))
        print(f"records --check: {len(RUNS)} records, " + ("each of these files" if problems == 0 else f"{problems} not of these files"))
        return 1 if problems else 0
    if len(argv) == 4 and argv[1] == "--write" and argv[2] in RUNS:
        return write(argv[2], Path(argv[3]).resolve())
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
