# 007 — The shape of the light-time callbacks

**Status**: Accepted (D14). P1 checked the forms on three targets on 2026-12-20
**Date**: 2026-12-20

## Context

`light_time_correction` takes two closures, the planet's and the Earth's heliocentric place at a date, each `Fn(f64) -> (f64, f64, f64)`.
A callee held in a variable returns one word in Cyrius, and a capturing closure takes at most three parameters on Windows. falak met the
same limits with its perturbation forces (its ADR 011).

## Decision

falak's shape: **two parameters**, `cb(ctx, call)`.

- `ctx` is the caller's word, passed through untouched.
- `call` is a `*JyotishPlaceCall { jd, lon_deg, lat_deg, radius_au: f64 }`. jyotish fills `jd`; the callee fills the other three.

Each of the two callbacks has its own `ctx`. A null callback is `JYOTISH_ERR_INVALID_PARAMETER`, so the function returns a code where
1.1.0's cannot fail.

## Consequences

- **Positive** — a plain function, a function with a context and a capturing closure all work on the three targets, and the shape is
  the one falak's users know.
- **Negative** — a result passes through memory at each of the four calls.

## Alternatives considered

- **`cb(jd, out)`, with no context.** Rejected: a plain function could not know which planet it is for.

## Update (M4, 2026-12-20)

**A callback's code comes back.** A function returns `JYOTISH_ERR_NONE`, and any other code ends the correction and is returned, with the result as it was, as the
root finder does with its own (`_jyotish_find_root`). 1.1.0's closures cannot fail, and unwrap what can; here a planet's refusal reaches the caller.

**The record's type goes on the parameter**: `fn cb(ctx, call: *JyotishPlaceCall): i64`. Assigning the untyped word to a typed pointer inside the function works too,
but draws the compiler's `assigning non-pointer to typed pointer`.
