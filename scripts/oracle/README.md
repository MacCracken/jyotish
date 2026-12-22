# scripts/oracle — jyotish's reference

The reference is **accuracy**, by three gates ([ADR 003](../../docs/adr/003-three-gates-truth-bits-sky.md)). Rust 1.1.0 says what to port;
nothing here compiles or runs it. Python 3's standard library and MPFR through ctypes, and C where a library needs it.

`bash scripts/gates.sh` needs the published sources (`published.py --fetch .`, once), and runs every check below in minutes, but the long runs: `p6_cost.py`, which is measured, and those with a record, which it checks:
`truth_mutants.py .` (mutants.txt), and the truth gate in full, the presence check and probes P2 and P7 (`records.py`, records.txt). Run them after a change to
the files they depend on.

```sh
python3 -I -B scripts/oracle/mpfr_ref.py               # the MPFR binding's self-checks
python3 -I -B scripts/oracle/golden.py                 # the row format's and Rust's number texts' self-checks
python3 -I -B scripts/oracle/spec_facts.py --check .   # the record of 1.1.0 equals its text
python3 -I -B scripts/oracle/gen.py --write .          # write tests/golden/ and the generated files; tests/parity.tcyr replays what modules.txt lists
python3 -I -B scripts/oracle/gen.py --check .          # every generated file is current
python3 -I -B scripts/oracle/gen.py --digests .        # the corpus matches digests.txt
python3 -I -B scripts/oracle/mpfr_ref.py --check .     # every single-primitive class-C row against MPFR
python3 -I -B scripts/oracle/cr_verify.py --quick      # P2: the correctly rounded functions on three targets
python3 -I -B scripts/literals.py --check .            # every float literal in src/ has the spec's value
python3 -I -B scripts/oracle/published.py --fetch .    # once, with the network: the published sources, at pinned hashes (73 MB)
python3 -I -B scripts/oracle/published.py --check .    # the record equals what the files say
python3 -I -B scripts/oracle/theories.py --check .     # P3: every series term against its publisher's file (--measure: the truncations)
python3 -I -B scripts/oracle/constants.py --check .    # P3: every number of the code against its source (--stars, --self-test)
python3 -I -B scripts/oracle/model_check.py            # the models against the Rust text, function by function
python3 -I -B scripts/oracle/records.py --write truth . # the truth gate and the presence check, recorded (--check: the gate; accuracy, primitives)
python3 -I -B scripts/oracle/truth_check.py .          # P4, the truth gate: every function against its exact value (--old: 1.1.0's forms; half an hour on 14 cores)
python3 -I -B scripts/oracle/truth/presence.py         # whether a rising or setting happens on a day
python3 -I -B scripts/oracle/truth_mutants.py .        # planted faults in every literal of the models (half an hour; --check: the record)
python3 -I -B scripts/probes/p5_json.py                # P5: 1.x's JSON on three targets
python3 -I -B scripts/probes/p6_cost.py                # P6: the cost of each bench (alone on the host)
python3 -I -B scripts/oracle/erfa_ref.py .             # build ERFA (gcc) and run its own tests
python3 -I -B scripts/probes/p7_accuracy.py .          # P7: every documented accuracy (downloads, gcc; a minute or two)
bash scripts/probes/run.sh                             # P1: the language forms and the tables on three targets
python3 -I -B scripts/surface_parity.py .              # every public item of a landed module has its Cyrius name, or an ADR 002 row (--list)
python3 -I -B scripts/rust_test_ledger.py .            # write the ledger of 1.1.0's tests, examples and benches (--check: the gate)
python3 -I -B scripts/upstream_ledger.py --check       # the port plan's §8 against src/ and the upstream repositories
python3 -I -B scripts/doc_links.py .                   # every relative link, and every name a guide uses
```

| File | What it holds |
|---|---|
| `mpfr_ref.py` | the transcendentals 1.1.0 calls and decimal texts, each rounded once |
| `golden.py` | the golden row format (its docstring is the specification), and Rust's `{}` and `{:.N}` and serde_json's texts by exact arithmetic |
| `rustsrc.py` | reads 1.1.0's text in `rust-old/`, one function a question |
| `spec_facts.py`, `spec_facts.txt` | the recorded answers (D17). Every tool gets its answers from the record |
| `gen.py`, `digests.txt` | the golden corpus and the generated Cyrius files; the corpus is never committed, its digests are |
| `cr_verify.py` | probe P2 |
| `published.py`, `published.txt` | the sources: their addresses, terms and sha256, and the numbers read from them. The files stay in `downloads/`, never committed |
| `theories.py`, `series.c` | probe P3's tables: the readers of the theories' files, which gen.py will write the port's tables from, and the sums that measure a truncation |
| `constants.py` | probe P3's numbers: each one's source, the listed changes and the guards |
| `model/` | every function in binary64, in the port's operation order; `v110.py` has 1.1.0's form of those a repair changes; `jsontext.py` its JSON; `falak.py` what the orbital bridge calls of falak 2.1.1, written again (ADR 008) |
| `truth/` | the exact values: `real.py` (256-bit numbers), `sky.py`, `formulas.py`, `searches.py`, and `cases.py`, what the gate runs |
| `sky.py`, `sky.cyr`, `sky_orbital.cyr` | the sky gate: the bundle's apparent places, and the bridge's two-body places, against DE440 |
| `milestones.py` | which milestone each spec file belongs to, and `LANDED`, the one list a module's part edits |
| `erfa_ref.py` | ERFA 2.0.1, built under `build/erfa/` and called through ctypes. Measured, never gated |

**To change a generated file**, change the generator: `--write`, read the diff, then `--record` and commit `digests.txt`.
**To read something new from the spec**, add a `@fact` reader to `rustsrc.py`, then `spec_facts.py --freeze .`.

**Large tables are recorded by digest**: name, rows, shape and the sha256 of their values (`rustsrc.canonical`). A table generated from its
publisher's file has to match it. `rustsrc.table` reads one live from `rust-old/`, for a comparison term by term.
