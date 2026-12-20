# jyotish — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences, process and procedures (durable); this file is **state**
> (volatile).

## Version

**1.1.0** in `VERSION`, which stays there until the port's release milestone (M8) sets 2.0.0. The Rust crate 1.1.0 (tag `1.1.0`, commit
4d9269c, crates.io 2026-12-13) is the last Rust release and the port's functional spec.

## Port progress

The plan of record is [`jyotish-port-plan.md`](jyotish-port-plan.md); its decisions D1–D18 are in
[ADR 001](../adr/001-cyrius-port-rust-spec-accuracy-reference.md).

| Part | Status |
|---|---|
| M0 part 1: the freeze, the scaffold, the manifest, the documents and ADRs 001–007 | done 2026-12-20 (9ec69f3) |
| M0 part 2: the oracle core, the recorded spec facts; P1 (language forms and tables), P2 (ganita's functions) | done 2026-12-20 (3aa9dce) |
| M0 part 3: the published sources at pinned hashes; P3 (constants and tables), P7 (documented accuracy against DE441 and ERFA) | done 2026-12-20 (1c2036e); A3–A11 accepted the same day |
| M0 part 4: the truth model and P4 (every function; confirms K), P5 (JSON), P6 (cost) | done 2026-12-20, awaiting the maintainer's commit and word on its proposals |
| M0 part 5: `gates.sh`, the ledgers, planted faults; CI runs the gates | — |
| M1–M8 | — |

The split of M0 into parts follows the sibling ports. **P3, P4 and P7 report to the maintainer before any module is written** (plan §6).

### M0 part 4, 2026-12-20

- **P4**: every function in binary64 and at 256 bits; 278 cases, 132,726 rows, none past K = 16. Five groups of conflicts, proposed as A12–A16.
- **P5**: 1.x's JSON for 16 types, 0 differences on three targets. **P6**: the cost of the 49 benches.
- The port's tables come from the published files alone (`theories.py`): VSOP87D has 5,880 terms, 546 more than 1.1.0 (A10).
- No Cyrius file changed, so the suites were not run again.

### M0 part 3, 2026-12-20

- **The sources**: 76 files at pinned hashes, 73 MB, from the IMCCE, the Paris Observatory, the USNO, JPL, NASA, ESA, NumFOCUS and others. CDS was down; ESA's
  archive served Hipparcos, and the Internet Archive the JPL table that still had Pluto.
- **P3**: 38,896 series terms and 1,087 numbers against their sources. Every term is right.
- **P7**: every documented rms holds. Six maxima, the stations, chapter 47's Moon at its worst and the lunar γ do not.
- **New conflicts**, each a row of [ADR 002](../adr/002-port-api-divergences.md): Diphda's right ascension is 3.8° wrong and six other stars are off (A3); the Sun's
  rise and set, 5 s (A5); a precession cut at t³ (A6); VSOP87D's truncation, 0.16″ where 0.1″ is documented (A10).
- **Planted faults**: 11 in the tables and records and 466 changed digits in the constants, all caught.
- No Cyrius file changed, so the suites were not run again.
- The details are in [`port-parity.md`](port-parity.md).

### M0 part 2, 2026-12-20

- **The reference core** is in [`scripts/oracle/`](../../scripts/oracle/README.md): falak 2.0.1's tools, re-pointed. MPFR's binding is checked
  against series of its own in fixed point.
- **The spec is recorded**: 511 facts, which give the plan's counts again: 178 public functions, 18 structs, 13 enums, 404 tests, 114
  documentation examples, 49 benches, 17 spans, 5 events, 16 serde types and 38,896 terms. A table of more than 64 rows is recorded by the
  sha256 of its values.
- **P1**: 72 checks of the language forms, and every table and 1,170 TOP2013 sums to the bit, on three targets.
- **P2**: 2,268,736 arguments a target against MPFR, 0 mismatches.
- **The golden corpus** has its first two modules, `math` and `text`: 8,133 rows.
- **Planted faults**: 13, all caught: 11 in the reference tools, and the self-tests of P1's tables and of P2.
- The details are in [`port-parity.md`](port-parity.md).

### M0 part 1, 2026-12-20

- **The freeze**
  - `main` differed from the tag only by the port plan. GitHub's tag archive was compared with the local tag: 88 of 89 entries are equal
    files, and the other is the link named below.
  - 82 files moved to `rust-old/`, each equal to the tag's. The only extra is `LINES_OF_SOURCE.txt`, which the scaffold writes.
    `README.md`, `CONTRIBUTING.md` and `CLAUDE.md` are copies there: 1.1.0 compiles the README's example as a documentation test.
  - `CHANGELOG.md`, `LICENSE`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `VERSION` and `.gitignore` stayed at the root.
- **The scaffold**
  - `cargo clean` removed 3.8 GB of build output, then `cyrius port .` ran at 6.7.24. `BENCHMARKS.md`, the seven Rust scripts, the old
    roadmap and the old module map were moved by hand.
  - `.claude/worktrees/falak` is gone: a tracked link to `/home/macro/Repos/falak`, for which takumi refused the source archive.
- **The documents**: `CLAUDE.md` and `CONTRIBUTING.md` carry Cyrius rules. The README still said the Moon came from Meeus's abridgement;
  it has been ELP/MPP02 since 1.1.0.
- **The manifest**: `[deps] stdlib` holds only what the scaffold calls. `[lib]` is added with the first module (M1).
- **Found**: kiran 1.0.0 on crates.io depends on `jyotish ^1.0`. The plan's draft said nothing did.
- **Checks**, at 6.7.24: `deps --locked`, `build`, `test` and `test --bounds` on x86_64 ELF, `test` on aarch64 (qemu) and PE (wine),
  `fuzz --poison`, `bench`, `fmt --check`, `lint`, `doc --check`, `vet` and `audit` pass with no warning. Every relative link in the
  documents resolves.

## Filed upstream

Nothing yet. L1 (plan §8), cyrius's limit of 16,384 distinct float literals, waits for the maintainer's word.

## Toolchain

- **Cyrius pin**: 6.7.24 (`cyrius.cyml` `[package].cyrius`)
- **Reference tooling**: Python 3 and MPFR 4.2.2 through ctypes; gcc 16.2.1 for ERFA 2.0.1 and the series sums. No Rust.

## Source

- **Rust spec**: `rust-old/`, 5,219 lines of library code and 40,670 of tables. Frozen.
- **Cyrius port**: the scaffold only (`src/main.cyr` and the test, bench and fuzz stubs).

## Tests

The smoke suite has 2 assertions. Of 1.1.0's 404 tests and 114 documentation examples, none is ported yet.

## Dependencies

stdlib only: string, fmt, alloc, vec, str, syscalls, io, math, ganita; for tests, assert and bench.

## Consumers

kiran 1.0.0 (Rust) stays on crates.io 1.x. hoosh and agnosai do not list jyotish today. Consumer and bridge work waits until the port, its
audit and the repairs are done. The zugot recipe still names 1.0.0, and the agnosticos page still says Rust.

## Next

The maintainer's word on P4's proposals: rows A12–A16, a planet's own parallax in A5, and API rows 17 and 18 of [ADR 002](../adr/002-port-api-divergences.md).
Then M0 part 5: `gates.sh`, the ledgers, CI, and the full run of `truth_mutants.py` that writes its record.
