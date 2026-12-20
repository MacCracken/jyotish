# 002 — The divergence register from Rust 1.1.0

**Status**: Accepted (rows are appended as the port finds them, never renumbered)
**Date**: 2026-12-20

## Context

The port carries 1.1.0's functions and features ([ADR 001](001-cyrius-port-rust-spec-accuracy-reference.md)), but Cyrius is not
Rust, and accuracy rather than 1.1.0 decides values. Consumers moving from 1.x need one list of what differs.

## Decision

Every observable difference from 1.1.0 has a row here. An item of 1.1.0's public surface with neither a Cyrius counterpart nor a row
fails the surface gate. The migration guide (M8) is written from this register.

### The API

| # | Rust 1.1.0 | Cyrius 2.0.0 | Compared by |
|---|---|---|---|
| 1 | methods, `new`, `Default` | `jyotish_<type>_<method>(p, …)`, `jyotish_<type>_new(out, …)` | per function |
| 2 | `Result<T, JyotishError>`, `JyotishError` | the function returns a `JYOTISH_ERR_*` code, `JYOTISH_ERR_NONE` on success, fills its result through an out-pointer, and takes an `err: *JyotishError`, which may be 0, for the message | code and text, class A |
| 3 | `From<std::io::Error>`, and the operating system's text in an I/O message | the `IO` code, with a message of the port's own | code |
| 4 | `[f64; 3]`, `Matrix3`, `[f64; 12]`, and tuples of more than three values | records passed by pointer, results through an out-pointer (D13) | element-wise |
| 5 | `light_time_correction<F, G>` | two callbacks, `cb(ctx, call)` ([ADR 007](007-light-time-callbacks.md)) | golden rows |
| 6 | `Option<T>` results and fields | a presence flag plus the value | class A |
| 7 | `Vec` and `String` results | owned arrays and byte strings with `_init` and `_drop`; an allocation failure returns `JYOTISH_ERR_OUT_OF_MEMORY` where Rust aborts | element-wise |
| 8 | enums, `#[non_exhaustive]` or not | integer `JYOTISH_*` members, append-only, with the `_ =>` arm. A number that is no member is refused | class A |
| 9 | `i32` years, `u32` months, days and hours | a value past the Rust type's range is `JYOTISH_ERR_INVALID_PARAMETER` | tests |
| 10 | glibc's functions | correctly rounded ([ADR 004](004-correct-rounding-and-rust-float-semantics.md)) | class F, listed |
| 11 | the `meeus` and `jpl` features | always in the bundle; dead-code elimination drops what is not called (D7) | — |
| 12 | the `orbital` feature: `solve_kepler`, `heliocentric_state`, `compute_position`, `orbital_period_days`, `orbital_velocity_km_s` and `HeliocentricState` | a reserved name, not in 2.0's `cyrius.cyml` (D9) | — |
| 13 | the `logging` feature and tracing's line format | `-D JYOTISH_LOGGING`, and sakshi's line format (D8) | each span's and event's level and name |
| 14 | `SpkFile` is `Sync`, behind a `Mutex` | an open kernel belongs to one thread (D15) | — |
| 15 | `Debug` text on every type | not carried: JSON is the text form | — |
| 16 | a float read from JSON can be off in the last place, because serde_json was built without `float_roundtrip` (measured by tara, its ADR 002 row 15) | correctly rounded, so every value written reads back to the bit | class A |

### Accuracy

Values the port repairs (D4). The candidates are S1, S2 and F1–F8 in the [port plan](../development/jyotish-port-plan.md) §3.2. **A row
is added here when probe P3, P4 or P7 confirms its candidate**, with 1.1.0's value or formula, the accurate one and the measured
difference. None is confirmed yet.

## Consequences

- **Positive** — a consumer reads one table to migrate.
- **Negative** — the register has to be kept current in every part; the surface gate enforces the API half of it.

## Alternatives considered

- **Record differences in the CHANGELOG only.** Rejected: a gate cannot read prose.
