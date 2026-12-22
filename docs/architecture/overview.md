# Architecture Overview

The library's modules, how data goes through them, and the conventions they share. The map of the Rust crate 1.1.0 they are ported from is in
[`rust-old/`](../../rust-old/docs/architecture/modules.md).

## Module map

One bundle, `dist/jyotish.cyr`, and the bridge's beside it. The order is the dependency order in `cyrius.cyml` `[lib]`, and no `src/` file
includes another.

| Module | Ported at | Content |
|---|---|---|
| `mathx`, `constants`, `owned`, `json` | M1 | correctly rounded functions and Rust's float rules ([ADR 004](../adr/004-correct-rounding-and-rust-float-semantics.md)); generated constants; owned arrays; the JSON parts ([ADR 005](../adr/005-json-byte-compatible-with-1x.md)) |
| `error`, `logging`, `num`, `planet`, `coords` | M1 | codes and messages; spans under `-D JYOTISH_LOGGING`; Kahan sums and the root finder; bodies and positions; angles, ecliptic to equatorial, mean obliquity |
| `calendar`, `delta_t`, `nutation`, `iau2000a`, `frames` | M2 | Julian dates and sidereal time; TT − UT1; IAU 2000B, 2000A and 2006 nutation, precession; ICRS, FK5 and of-date frames |
| `vsop87`, `top2013`, `elp2000` | M3 | the planetary and lunar theories, with their generated tables ([ADR 006](../adr/006-series-tables-as-bit-patterns.md)) |
| `sun`, `moon`, `planetary`, `aberration`, `apparent` | M4 | geometric places, then light-time, deflection, aberration and nutation; the Meeus forms |
| `star`, `refraction`, `parallax`, `physical` | M5 | the 58 navigational stars; the observer's sky; sizes, phases and elongations |
| `zodiac`, `house`, `aspect` | M5 | signs and the Lahiri ayanamsa; four house systems; aspects |
| `event`, `phase`, `transit`, `phenomena`, `riseset`, `eclipse`; `search`, which they share | M6, 2.0.1 | seasons, conjunctions, lunar phases, ingresses, stations, elongations, rise and set, eclipses |
| `jpl` | M7 | the reader of JPL's SPK kernels, `daf` in it, and apparent places from them |

`orbital`, the bridge to falak, came after the port and its audit (D9). It is `[lib.orbital]`, a bundle of its own, `dist/jyotish-orbital.cyr`, on
falak 2.1.1 ([ADR 008](../adr/008-orbital-bridge-on-falak.md)): a program lists it after jyotish's bundle and falak's, and the core needs
nothing of falak. It calls falak's public names alone, and the core's mean elements, precession and errors.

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
