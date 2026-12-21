# Jyotish — Claude Code Instructions

> **Core rule**: this file is **preferences, process, and procedures** — durable rules that change rarely. Volatile state
> (current version, port progress, test counts, consumers) lives in
> [`docs/development/state.md`](docs/development/state.md). Do not inline state here.

## Project Identity

**Jyotish** (Sanskrit: ज्योतिष — science of light/celestial bodies) — Astronomical computation and celestial event prediction for AGNOS

- **Type**: Flat library (Cyrius), ported from the Rust crate 1.1.0 as 2.0.0
- **License**: GPL-3.0-only
- **Language**: Cyrius. The toolchain is pinned in `cyrius.cyml` `[package].cyrius`
- **Version**: `VERSION` at the project root is the source of truth. Don't inline the number here
- **Functional spec**: jyotish 1.1.0 (tag `1.1.0`), frozen at `rust-old/`. It says *what* to port. It is read as text: never
  compiled, run or edited
- **Reference**: accuracy, by three gates: the truth, the bits and the sky ([ADR 003](docs/adr/003-three-gates-truth-bits-sky.md)).
  A golden value is never what any implementation printed
- **Precision**: f64 only
- **Plan of record**: [`docs/development/jyotish-port-plan.md`](docs/development/jyotish-port-plan.md), with the ADRs in
  [`docs/adr/`](docs/adr/)

## Consumers

hoosh (celestial context), agnosai (astronomical reasoning), joshua and kiran (game world astronomy). The current list and pins are in
`state.md`. **Bridge and consumer work waits** until the port, its audit and the repairs are done.

**Depends on**: the Cyrius stdlib only.

## Development Process

### P(-1): Scaffold Hardening (before any new features)

0. Read roadmap, the port plan, CHANGELOG, and open issues — know what was intended before auditing what was built
1. Test + benchmark sweep of existing code
2. Cleanliness check (below)
3. Get baseline benchmarks
4. Internal deep review — gaps, optimizations, security, logging/errors, docs
5. External research — domain completeness, missing capabilities, best practices, world-class accuracy
6. Cleanliness check — must be clean after review
7. Additional tests/benchmarks from findings
8. Post-review benchmarks — prove the wins
9. Repeat if heavy

### Work Loop / Working Loop (continuous)

1. Work phase — during the port, one part at a time in the plan's milestone order (§5)
2. Cleanliness check
3. Test + benchmark additions: truth rows, golden rows, DE441 rows, JSON round trips, the Rust tests ported, bench twins
4. Run benchmarks, recorded against the Rust record (`docs/benchmarks-rust-v-cyrius.md`)
5. Internal review — performance, memory, security, throughput, correctness, and the surface against 1.1.0's
6. Cleanliness check — must be clean after review
7. Deeper tests/benchmarks from review observations
8. Run benchmarks again — prove the wins
9. Documentation — update CHANGELOG, `state.md`, roadmap, docs

### Cleanliness check

```sh
cyrius fmt --check <files>
cyrius lint <files>             # exits 0 with warnings: read its output
cyrius vet src/main.cyr
cyrius doc --check <files>      # every public fn documented
cyrius build src/main.cyr build/jyotish
cyrius test                     # must be warning-free, not just passing
cyrius test --bounds
cyrius bench
cyrius deps --locked
cyrius audit                    # never pipe it: you would read the last command's exit status
```

The suites run on three targets, one at a time: x86_64 ELF, x86_64 PE (`cyrius test --win`, under wine) and aarch64
(`cyrius test --aarch64`, under qemu). Wine can lose output and still exit 0, so read the summary lines.

**`bash scripts/gates.sh` runs all of it** with the reference, the ledgers and the probes, and CI runs the same script. It is green before
a part is called done.

**The gate and CI take minutes, never hours.** A run that depends on the oracle's files alone (the truth gate in full, the mutants, probes
P2 and P7) is not repeated in the gate: it leaves a record of the files it ran on, and the gate checks the record. After a change to those
files, run them before the gate: `scripts/oracle/truth_mutants.py .` and `scripts/oracle/records.py --write <run> .` (truth, accuracy,
primitives). A new check of more than a minute or so is recorded the same way, not added to the gate.

## Porting rules

- **Everything but the bridge ports.** Every Rust module, feature, test, benchmark and example gets a Cyrius counterpart or an ADR 002
  row. No new feature folds into 2.0.0 (D16)
- **Accuracy wins a conflict** (D4), and an ADR 002 row records both values. A method 1.1.0 documents as approximate ports as it is
- **The truth and the model come first.** Both are written in Python *before* the Cyrius twin. The truth comes from definitions and
  cited sources, never from Rust's formula
- **Transcribe series and searches exactly**: same term order, Kahan sums, brackets, caps and termination tests. A change needs the
  truth gate's evidence
- **Never widen a parity class, never raise K, and never loosen a DE441 bound** to make a row pass
- **Constants and tables are generated** from their published sources, never typed by hand
- **One part at a time.** Each verified part ends with a summary and a request to commit before the next part starts

## Cyrius rules

- **Enums are append-only** `JYOTISH_*` integers, never renumbered, matched with an `_ =>` arm
- **`#must_use`** on all pure functions
- **No abort path in library code**: no `+?` / `-?` / `*?`, `assert_fatal`, `panic`, `unwrap` or `vec_push` in `src/`
- **Fallible functions** return a `JYOTISH_ERR_*` code (`JYOTISH_ERR_NONE` is 0), write results through out-pointers, and take
  `err: *JyotishError`, which may be 0, for the message
- **Names** (D6): `jyotish_*` functions, `Jyotish*` structs, `_jyotish_*` private helpers, `JYOTISH_*` constants
- No `src/` file includes another; the order is `[lib] modules` in `cyrius.cyml`
- A stdlib leaf joins the manifest with its first caller

### f64 hygiene

- The **left** operand types the operator: write `2.0 * x`, never `2 * x`
- Bind every call result to a `: f64` local before using it in an operator or comparison
- Wherever Rust writes `-x`, write unary minus on a typed f64, never `0.0 - x`: the two differ in a zero's sign
- Never test an f64 for truth (`if (x)`): it tests bits, so −0.0 is true
- No exponent form in literals; write them positionally
- `p + n` on a `*f64` steps **n elements**; `&a + n` steps n bytes
- Transcendentals go through `src/mathx.cyr`'s `_jyotish_*` wrappers, never the builtins (ADR 004)
- Every f64 type diagnostic is a warning, not an error, and each one is a bug

## DO NOT

- **Do not commit or push** — the user handles all git operations (commit, push, tag); this includes `git add`, `git mv` and anything
  that stages
- **NEVER use `gh` CLI** — use `curl` to GitHub API only
- **Do not edit `rust-old/`** — it is the frozen spec
- **Do not add Rust to the tooling** — no cargo step, crate or binary in `scripts/` or the gates
- **Do not commit `tests/golden/`**, `build/` or `scripts/oracle/downloads/`
- Do not modify `lib/` (vendored by `cyrius deps`)
- **Do not update VERSION without explicit user permission**

## Documentation

- Port plan: `docs/development/jyotish-port-plan.md`
- Live state: `docs/development/state.md`
- Roadmap: `docs/development/roadmap.md`
- Architecture and module map: `docs/architecture/overview.md`
- Decisions: `docs/adr/`
- Benchmarks: `docs/benchmarks-rust-v-cyrius.md`
- Changelog: `CHANGELOG.md` ([Keep a Changelog](https://keepachangelog.com/)); a performance claim carries its numbers
