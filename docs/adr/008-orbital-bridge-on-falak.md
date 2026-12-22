# 008 — The orbital bridge, on falak

**Status**: Accepted (the maintainer, 2026-12-21: "Accept, start part 1")
**Date**: 2026-12-21

## Context

1.1.0's `orbital` feature put five functions and one record on falak 1.x: `solve_kepler`, `heliocentric_state`, `compute_position`,
`orbital_period_days`, `orbital_velocity_km_s` and `HeliocentricState`, with falak's `OrbitalElements` exported again as `FalakOrbitalElements`. It has 13
tests and 5 documentation examples, and no benches, spans or JSON. 2.0 held all of it back (D9, ADR 002 row 12) until the port, its audit and the repairs were done.
They are, in 2.0.1.

falak 2.1.1 is a Cyrius library, released 2026-12-21. Its 2.1.0 has the fault in its buffers that jyotish 2.0.0 had, so 2.1.1 is the least tag to stand on. falak's
[ADR 012](https://github.com/MacCracken/falak/blob/main/docs/adr/012-how-bridges-are-built.md) says how its own bridges, to tara and to impetus, are built.

Of the other libraries, only falak's roadmap expects a bridge of jyotish, and it is this one. None waits for a port.

**A probe on 2026-12-21** built one program on jyotish 2.0.1 and falak 2.1.1 that asks falak for a true anomaly and a state and jyotish for Mars by VSOP87D:

- No name of one library is the other's. The only warning is the compiler's `large static data`, which the gate allows a build that reads the big tables.
- It prints the same digits on x86_64, aarch64 and Windows, and is 845 KB on x86_64 with dead code removed.
- Between them the two bundles have 709 distinct float literals, of cyrius's 16,384 (L1).

## Decision

**`src/orbital.cyr`, on falak 2.1.1, as `dist/jyotish-orbital.cyr`**, built as falak's ADR 012 builds falak's bridges.

**One file and one bundle.** A program lists `dist/jyotish.cyr`, then falak's `dist/falak.cyr`, then `dist/jyotish-orbital.cyr`. The core does not change and keeps
no dependency, so a program that has no bridge pays nothing for it.

**In `cyrius.cyml`**: an optional `[deps.falak]` at tag 2.1.1 with `modules = ["dist/falak.cyr"]`, `[features] orbital = ["falak"]` and `[lib.orbital]`. `lib/`
holds falak's bundle, about 450 KB, so that the suites and the gate need no flag.

**The surface is 1.1.0's.** The module's name goes in front (D6), because `compute_position` is `planetary`'s too:

| 1.1.0 | 2.1.0 |
|---|---|
| `solve_kepler(mean_anomaly, eccentricity)` | `jyotish_orbital_solve_kepler(out, mean_anomaly, eccentricity, err)` |
| `heliocentric_state(planet, jd)` | `jyotish_orbital_heliocentric_state(out, planet, jd, err)` |
| `compute_position(planet, jd)` | `jyotish_orbital_compute_position(out, planet, jd, err)` |
| `orbital_period_days(semi_major_axis_au)` | `jyotish_orbital_period_days(semi_major_axis_au): f64` |
| `orbital_velocity_km_s(distance_au, semi_major_axis_au)` | `jyotish_orbital_velocity_km_s(distance_au, semi_major_axis_au): f64` |
| `HeliocentricState` | `JyotishHeliocentricState { position: f64[3]; velocity: f64[3]; }` |
| `FalakOrbitalElements`, exported again | falak's own `FalakOrbitalElements`: a program with the bridge has falak's bundle |

The two functions that give no code answer a NaN where 1.1.0's formula has one (ADR 002 row 8).

**It calls falak's public names only**: `falak_mean_to_true_anomaly`, `falak_orbital_elements_new`, `falak_elements_to_state`, `falak_orbital_period`,
`falak_vis_viva` and falak's constants. It holds no second copy of anything falak does. A failure of falak's comes back as 1.1.0 turned it:

- the solver's and the state's as `JYOTISH_ERR_MATH`, with falak's text after "Kepler solver: " or "state vector: ";
- the elements' as `JYOTISH_ERR_INVALID_PARAMETER`, after "orbital elements: ";
- the Sun and the Moon as `JYOTISH_ERR_INVALID_PARAMETER`, "use sun/moon modules for Sun/Moon positions".

**Two rows for ADR 002 (D4)**, measured on 2026-12-21:

| Row | Where | 1.1.0 | 2.1.0 | What it moves |
|---|---|---|---|---|
| A25 | every function but `solve_kepler` | μ☉ = 1.32712440018e20 m³/s², DE405's | falak's, DE440's 1.3271244004127946e20 | speeds by 8.8e-11 of themselves; places not at all |
| A26 | `orbital_period_days` | 365.256363 · a^1.5: the Earth's sidereal year, which holds the Earth's own mass | 2π √(a³/μ☉), Kepler's third law for a body of the Sun, by `falak_orbital_period` | every period by 1.47e-6: 46 s at 1 au, 87 s for Mars, 3.2 h at Pluto's 39.48 au |

1.1.0's tests of the period still hold: 365.25 ± 0.1 days at 1 au, and 687 ± 2 for Mars.

**The rest ports as 1.1.0 documents it**: a two-body orbit on Standish's mean elements, "arcminutes; up to ~10′ for Jupiter and Saturn". That is its method,
not a fault (D4). The sky gate measures how far `compute_position` is from DE440 and fixes its bound from that.

**Checked as the core is** (ADR 003):

- **The truth** of each function at 256 bits, from its definition: Kepler's equation solved, the state from the elements, the period and the speed.
- **The model** in binary64, with falak's constants read from its bundle in `lib/`, to the bit, as falak's stellar model reads tara's. falak 2.1.1's three
  functions are written again from its source: falak's bridge to tara needs none of tara's functions in its model, so this is new here.
- **Golden rows** at 0 ulp on three targets. They run through falak's own code, so a model that strays from falak's bits fails at once.
- **Planted faults**, DE440 for `compute_position`, 1.1.0's 13 tests and 5 examples off "held", benches of the bridge's own since 1.1.0 has none, and a section
  of the migration guide.

**In two parts**, each ending with the full gate and a request to commit:

1. The truth, the model, the measurements of A25, A26 and the sky bound, and the golden rows. They are reported before any Cyrius is written.
2. `src/orbital.cyr`, its bundle, the manifest, the suites, the gate and the documents.

Then `VERSION` 2.1.0, on the maintainer's word.

## Consequences

- **Positive** — 1.1.0's whole surface is back. ADR 002 row 12 closes, and the test ledger holds nothing back.
- **Negative** — `lib/` holds falak's bundle, and a falak release reaches jyotish only when its tag is moved here.
- **Negative** — the bridge's bundle does not compile without falak's, so it is checked by `cyrius distlib --check`, as falak's own bridges are.
- **Neutral** — the zugot recipe ships the bridge's bundle from 2.1.0.

## Alternatives considered

- **1.1.0's μ☉ and year as they are.** The period would keep a fault that grows with the orbit, and the bridge would carry a second μ☉ beside falak's.
- **The bridge in the core bundle.** Every consumer would need falak.
- **A bundle that carries falak too.** A program that has falak already would have it twice.
- **No `orbital` at all.** D9 and falak's roadmap both expect it, and falak is in Cyrius.
