# 005 — JSON byte-compatible with 1.x

**Status**: Accepted (D11). P5 verified the forms on 2026-12-20, and the gate repeats it
**Date**: 2026-12-20

## Context

1.1.0 derives serde on 16 types, and stored documents exist in 1.x's form. Cyrius's `#derive` JSON does not write serde's enum form.

## Decision

Hand-written codecs on bayan's value tree, byte-compatible with 1.x's serde_json output in both directions:

- field names and order as declared; unit enums as their variant names (`"Mars"`, `"GreatestElongationEast"`);
- floats as their shortest round-trip text; a non-finite float writes `null`, which no number field takes;
- the reader's rules are serde's, as falak's and tara's readers have them.

The types: `Planet`, `PlanetaryPosition`, `PositionType`, `Season`, `LunarPhase`, `EclipseType`, `Eclipse`, `Phenomenon`,
`PhenomenonEvent`, `MotionState`, `Sign`, `Element`, `Modality`, `HouseSystem`, `AspectKind` and `Star`.

**`Star` needs care.** Its `name` and `bayer` are `&'static str`, so 1.1.0 can write any star and read one back only from text that
lives as long as the program. The port writes the same bytes. What its reader keeps is settled by P5.

`JyotishError`, `TypedPosition`, `Aspect`, `Ingress` and the other types without a serde derive have no JSON in 1.1.0 and get none.

**The versions that define 1.x's bytes**, from `rust-old/Cargo.lock`: serde 1.0.230 and serde_json 1.0.157, the same as falak's.

## Consequences

- **Positive** — 1.x documents read unchanged.
- **Negative** — 16 codecs to write and test by hand; each needs a byte round-trip test and a fuzzed reader.

## Alternatives considered

- **`#derive` JSON.** Rejected for the missing form above.
