# 001 — Port to Cyrius as 2.0.0: Rust 1.1.0 is the functional spec, accuracy is the reference

**Status**: Accepted
**Date**: 2026-12-20 (the maintainer accepted the port plan's decisions D1–D18: "Accept all, start M0")

## Context

AGNOS libraries are moving from Rust to Cyrius. jyotish 1.1.0, on crates.io since 2026-12-13, is the last Rust release. Its one
AGNOS dependency, falak, is optional and already ported.

The maintainer's goal: "Rust is taken as functionality and features - accuracy is the oracle. Moving away from Rust do not make
oracles in that language. Bridges can be held until after primary port process."

## Decision

jyotish 2.0.0 is a Cyrius library, and **everything but the bridge ports**. The plan of record is
[`jyotish-port-plan.md`](../development/jyotish-port-plan.md).

- **Rust 1.1.0 is the functional spec.** It sits in `rust-old/` as tagged and is read as text only: never compiled, run or edited.
- **Accuracy is the reference**, by three gates ([ADR 003](003-three-gates-truth-bits-sky.md)). A golden value is never what Rust
  printed.
- **Where the two disagree, accuracy wins.** The port repairs it, and [ADR 002](002-port-api-divergences.md) records it.
- **No Rust in the tooling.** Oracles, generators, ledgers and probes are Python (standard library, and MPFR through ctypes) and C.
- **Functional parity is gated without running Rust**: every public item has a counterpart or a row in ADR 002, and every Rust test
  has a port or a reason in the test ledger.
- **`orbital`, the falak bridge, waits** for the port, then its audit and the repairs.

The decisions, in short. The full text, and what was not chosen, are in plan §2.

| # | Decision |
|---|---|
| D1 | 2.0.0, f64 only |
| D2 | The golden corpus is generated, never committed; its sha256 digests are |
| D3 | Three gates: truth, bits and sky |
| D4 | Accuracy repairs formulas that lose digits, constants that are not their source's, and searches that answer a different question from their documentation, the planet stations and the Moon's rise and set among them. Methods documented as approximate port as they are |
| D5 | The same series terms as 1.1.0, regenerated from the original publications ([ADR 006](006-series-tables-as-bit-patterns.md)) |
| D6 | `jyotish_*`, `Jyotish*`, `_jyotish_*`, `JYOTISH_*` |
| D7 | One bundle, `dist/jyotish.cyr`, with `meeus` and `jpl` in it |
| D8 | Logging by `-D JYOTISH_LOGGING` over sakshi; `JYOTISH_LOG` keeps its name and default |
| D9 | `orbital` is a reserved name in 2.0.0 |
| D10 | `JYOTISH_ERR_*` codes with a `JyotishError` record; 1.1.0's text byte for byte |
| D11 | Hand-written JSON codecs, byte-compatible with 1.x ([ADR 005](005-json-byte-compatible-with-1x.md)) |
| D12 | ganita's correctly rounded functions ([ADR 004](004-correct-rounding-and-rust-float-semantics.md)) |
| D13 | Vectors, matrices and tuples past three values are records, results go through out-pointers; no hisab |
| D14 | `light_time_correction` takes callbacks of two parameters ([ADR 007](007-light-time-callbacks.md)) |
| D15 | An open kernel belongs to one thread; no lock |
| D16 | No new features fold into 2.0.0 |
| D17 | The maintainer does all git. The spec's facts are recorded at M0, so `rust-old/` can be deleted after 2.0 |
| D18 | The pin is cyrius 6.7.24 and follows releases through the port |

## Consequences

- **Positive**
  - The project verifies itself with Cyrius, Python, MPFR and C.
  - Values are the accurate ones, with the same bits on every target.
- **Negative**
  - Some results move by more than the last digit, Mercury's stations by minutes. Each is a row in ADR 002 and in the migration
    guide.
  - Correctly rounded trigonometry costs several times glibc's. Measured, not gated.
- **Neutral**
  - kiran 1.0.0 (Rust) stays on crates.io 1.x.

## Alternatives considered

- **A Rust oracle.** Rejected: it defines correct as what Rust printed, and the port exists to leave Rust.
- **Port the station and moonrise methods as they are, and repair them in 2.1.** Rejected (D4): the port would ship values known to
  be wrong.
