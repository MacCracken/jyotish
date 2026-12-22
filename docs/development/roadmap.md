# Jyotish Roadmap

> **The port to Cyrius is complete**, M0 to M8 (2026-12-20 and 21), and ships as 2.0.0; 2.0.1 has its audit's repairs, and 2.1.0 the bridge to
> falak. 1.1.0 is the final Rust release; it stays on crates.io and receives no new features. The plan of record is [`jyotish-port-plan.md`](jyotish-port-plan.md), and where things
> stand is in [`state.md`](state.md).

## 2.0.0 — the Cyrius port

Everything 1.1.0 does but its falak bridge, accurate by three gates ([ADR 003](../adr/003-three-gates-truth-bits-sky.md)), f64 only.

| Milestone | Content |
|---|---|
| M0 | Scaffold, the oracle, probes P1–P7, the gates |
| M1 | Foundation: math, memory, errors, logging, JSON, angles |
| M2 | Time and frames |
| M3 | Theories: VSOP87D, TOP2013, ELP/MPP02 |
| M4 | Positions, geometric and apparent |
| M5 | Observer and chart: stars, refraction, parallax, sizes, zodiac, houses, aspects |
| M6 | Events |
| M7 | JPL kernels |
| M8 | Release |

## After the port

The audit and its repairs first, then bridges, then consumers.

- **2.0.1** — the post-release audit and the repairs it called for, all sixteen: done 2026-12-21 ([audit](../audit/2026-12-21-audit.md))
- **Bridges** — `orbital`, on falak 2.1.1, as `dist/jyotish-orbital.cyr` ([ADR 008](../adr/008-orbital-bridge-on-falak.md)): 2.1.0, done 2026-12-21
- **Consumer corrections** — kiran and joshua once they have a Cyrius repository; hoosh, agnosai and avatara when they take jyotish up

## Candidates for 2.x

Nothing here folds into 2.0.0 (D16).

- [ ] Non-central eclipse types (`SolarTotalNonCentral`, …) instead of folding them into total and annular: from 1.1.0's roadmap
- [ ] More terms of the theories, where a consumer needs better than 0.1″ without a JPL kernel (D5)
- [ ] Nakshatra lookup and the quincunx aspect: bhava's roadmap lists both as done in jyotish, and 1.1.0 has neither
