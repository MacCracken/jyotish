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
| M0 part 1: the freeze, the scaffold, the manifest, the documents and ADRs 001–007 | done 2026-12-20, awaiting the maintainer's commit |
| M0 part 2: the oracle core, the recorded spec facts; P1 (language forms and tables), P2 (ganita's functions) | next |
| M0 part 3: the published sources at pinned hashes; P3 (constants and tables), P7 (documented accuracy against DE441 and ERFA) | — |
| M0 part 4: the truth model and P4 (every function; confirms K), P5 (JSON), P6 (cost) | — |
| M0 part 5: `gates.sh`, the ledgers, planted faults; CI runs the gates | — |
| M1–M8 | — |

The split of M0 into parts follows the sibling ports. **P3, P4 and P7 report to the maintainer before any module is written** (plan §6).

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
- **Reference tooling** (from M0 part 2): Python 3, MPFR through ctypes, and gcc. No Rust.

## Source

- **Rust spec**: `rust-old/`, 5,219 lines of library code and 40,670 of tables. Frozen.
- **Cyrius port**: the scaffold only (`src/main.cyr` and the test, bench and fuzz stubs).

## Tests

The smoke suite has 2 assertions. Of 1.1.0's 404 tests and 114 documentation examples, none is ported yet.

## Dependencies

stdlib only: string, fmt, alloc, vec, str, syscalls, io; for tests, assert and bench.

## Consumers

kiran 1.0.0 (Rust) stays on crates.io 1.x. hoosh and agnosai do not list jyotish today. Consumer and bridge work waits until the port, its
audit and the repairs are done. The zugot recipe still names 1.0.0, and the agnosticos page still says Rust.

## Next

M0 part 2: the oracle core, then P1 (the language forms and the tables, as gated scripts) and P2 (ganita's correctly rounded functions
over jyotish's arguments).
