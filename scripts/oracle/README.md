# scripts/oracle — jyotish's reference

The reference is **accuracy**, by three gates ([ADR 003](../../docs/adr/003-three-gates-truth-bits-sky.md)). Rust 1.1.0 says what to port;
nothing here compiles or runs it. Python 3's standard library and MPFR through ctypes, and C where a library needs it.

```sh
python3 -I -B scripts/oracle/mpfr_ref.py               # the MPFR binding's self-checks
python3 -I -B scripts/oracle/golden.py                 # the row format's and Rust's number texts' self-checks
python3 -I -B scripts/oracle/spec_facts.py --check .   # the record of 1.1.0 equals its text
python3 -I -B scripts/oracle/gen.py --write .          # write tests/golden/ and the generated files
python3 -I -B scripts/oracle/gen.py --check .          # every generated file is current
python3 -I -B scripts/oracle/gen.py --digests .        # the corpus matches digests.txt
python3 -I -B scripts/oracle/mpfr_ref.py --check .     # every single-primitive class-C row against MPFR
python3 -I -B scripts/oracle/cr_verify.py --quick      # P2: the correctly rounded functions on three targets
python3 -I -B scripts/literals.py --check .            # every float literal in src/ has the spec's value
bash scripts/probes/run.sh                             # P1: the language forms and the tables on three targets
```

| File | What it holds |
|---|---|
| `mpfr_ref.py` | the transcendentals 1.1.0 calls and decimal texts, each rounded once |
| `golden.py` | the golden row format (its docstring is the specification), and Rust's `{}` and `{:.N}` and serde_json's texts by exact arithmetic |
| `rustsrc.py` | reads 1.1.0's text in `rust-old/`, one function a question |
| `spec_facts.py`, `spec_facts.txt` | the recorded answers (D17). Every tool gets its answers from the record |
| `gen.py`, `digests.txt` | the golden corpus and the generated Cyrius files; the corpus is never committed, its digests are |
| `cr_verify.py` | probe P2 |

**To change a generated file**, change the generator: `--write`, read the diff, then `--record` and commit `digests.txt`.
**To read something new from the spec**, add a `@fact` reader to `rustsrc.py`, then `spec_facts.py --freeze .`.

**Large tables are recorded by digest**: name, rows, shape and the sha256 of their values (`rustsrc.canonical`). A table generated from its
publisher's file has to match it. `rustsrc.table` reads one live from `rust-old/`, for a comparison term by term.
