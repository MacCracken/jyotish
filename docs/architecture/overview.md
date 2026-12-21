# Architecture Overview

jyotish is mid-port from Rust to Cyrius. This page gives the Cyrius library's planned modules. The map of the Rust 1.1.0 crate they are
ported from is in [`rust-old/`](../../rust-old/docs/architecture/modules.md), and what has landed is in
[`state.md`](../development/state.md).

## Module map: Cyrius 2.0.0 (planned)

One bundle, `dist/jyotish.cyr`. The order is the dependency order in `cyrius.cyml` `[lib]`, and no `src/` file includes another.

| Module | Milestone | Content |
|---|---|---|
| `mathx`, `constants`, `owned`, `json` | M1 | correctly rounded functions and Rust's float rules ([ADR 004](../adr/004-correct-rounding-and-rust-float-semantics.md)); generated constants; owned arrays; the JSON parts ([ADR 005](../adr/005-json-byte-compatible-with-1x.md)) |
| `error`, `logging`, `num`, `planet`, `coords` | M1 | codes and messages; spans under `-D JYOTISH_LOGGING`; Kahan sums and the root finder; bodies and positions; angles, ecliptic to equatorial, mean obliquity |
| `calendar`, `delta_t`, `nutation`, `iau2000a`, `frames` | M2 | Julian dates and sidereal time; TT − UT1; IAU 2000B, 2000A and 2006 nutation, precession; ICRS, FK5 and of-date frames |
| `vsop87`, `top2013`, `elp2000` | M3 | the planetary and lunar theories, with their generated tables ([ADR 006](../adr/006-series-tables-as-bit-patterns.md)) |
| `sun`, `moon`, `planetary`, `aberration`, `apparent` | M4 | geometric places, then light-time, deflection, aberration and nutation; the Meeus forms |
| `star`, `refraction`, `parallax`, `physical` | M5 | the 58 navigational stars; the observer's sky; sizes, phases and elongations |
| `zodiac`, `house`, `aspect` | M5 | signs and the Lahiri ayanamsa; four house systems; aspects |
| `event`, `phase`, `transit`, `phenomena`, `riseset`, `eclipse` | M6 | seasons, conjunctions, lunar phases, ingresses, stations, elongations, rise and set, eclipses |
| `jpl` | M7 | the reader of JPL's SPK kernels, `daf` in it, and apparent places from them |

`orbital`, the bridge to falak, is not in 2.0.0 (D9).

## Data flow

```
published theories ──(generator)──► tables
                                      │
date ──► calendar, delta_t ──► vsop87 · top2013 · elp2000 ──► frames ──► sun · moon · planetary
                                                                               │
                        aberration, nutation ──► apparent ◄────────────────────┘
                                                    │              ▲
                 event · phase · transit · phenomena               jpl (a kernel file)
```

## Conventions

- Angles are in degrees at the API and radians inside. Distances are in au, and the Moon's in km where a name says so.
- Dates are Julian dates in TT, except where a name or comment says UT1. One f64 of Julian date resolves 40 µs.
- The common frame is the mean ecliptic and equinox of date, IAU 2006.
