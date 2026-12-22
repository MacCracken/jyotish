# jyotish Rust → Cyrius port plan

> **Plan of record.** The maintainer accepted D1–D18 (§2) on 2026-12-20 ("Accept all, start M0"), and M0 began the same day.
> [ADR 001](../adr/001-cyrius-port-rust-spec-accuracy-reference.md) records them. Progress is in [`state.md`](state.md).
>
> **The goal**, in the maintainer's words (2026-12-20): "Rust is taken as functionality and features - accuracy is the oracle.
> Moving away from Rust do not make oracles in that language. Bridges can be held until after primary port process."

Two references, each with its own job:

- **Functionality** comes from Rust **1.1.0**, read as text. It says which functions, types, guards, messages and tests exist.
  Nothing compiles or runs it.
- **Correct values** come from accuracy: exact mathematics in MPFR, the published theories and constants, and JPL DE441. No golden
  value is "what Rust printed". Where the two disagree, accuracy wins and the divergence register records it.

The template is **falak 2.0**, the newest port and the closest in kind, with tara's and bhava's rules where falak has none.

---

## 1. What is being ported

| Thing | Value | Source |
|---|---|---|
| Spec | jyotish **1.1.0**, tag `1.1.0`, commit 4d9269c; crates.io 2026-12-13. The last Rust release, by its own CHANGELOG | git, crates.io |
| Code | **5,219** library code lines (no tests, comments or blanks), and **40,670** lines of generated tables | counted over the non-test part of each file |
| Surface | 178 public functions and methods, 18 structs, 13 enums, 9 constants, one static catalogue of 58 stars | same |
| JSON | 16 serde types: 13 enums less `JyotishError`, and `PlanetaryPosition`, `Eclipse`, `PhenomenonEvent`, `Star` | `derive` attributes |
| Tests | **404**: 371 unit, 24 integration, 5 accuracy, 4 against a real JPL kernel. Also 114 documentation examples | `#[test]` and code-fence counts; not run |
| Benches | 49, recorded 2026-12-13. The CHANGELOG calls that machine heavily loaded, so the Rust column is a rough guide only | `bench-history.csv` |
| Features | `meeus`, `jpl`, `logging`, `orbital` (falak) | `Cargo.toml` |
| Toolchain | cyrius 6.7.24, installed and current | `cyrius version` |
| Consumers | **kiran 1.0.0** (Rust, crates.io) asks for `jyotish = "^1.0"`; no local repo. hoosh and agnosai are Cyrius already and do not list jyotish. avatara plans to | crates.io API, `cyrius.cyml` files |

**What is different from the siblings**

- **Tables.** 38,896 series terms. The largest table file in a sibling is 226 KB; jyotish's are about 2 MB (§4).
- **An external truth.** DE441 positions from JPL Horizons, 360 rows of them already in `tests/data/`, owe nothing to Rust.
- **Searches.** Most of the event code finds a root or a peak of a series, so a method can be wrong while every formula is right. §3
  has a measured case.
- **File input.** The `jpl` reader parses binary kernels from outside, so it needs the hostile-input care no sibling port needed.

---

## 2. Decisions, accepted 2026-12-20

**D4, D5 and D7 are the ones particular to jyotish.** The rest follow falak and tara.

| # | Question | Decision | Not chosen |
|---|---|---|---|
| D1 | Version, precision | **2.0.0, f64 only.** 1.1.0 has no f32 | An f32 tier |
| D2 | Golden corpus | Generated, not committed; its sha256 digests are committed and gated | Committing it |
| D3 | **Oracle** | Three parts (§3.1): exact mathematics in 256-bit MPFR (truth); the binary64 model, matched at 0 ulp on three targets (bits); DE441 for what the theories claim (sky). Python standard library, MPFR through ctypes, and C. No Rust | The bits gate alone: it would pass the station error of §3.2 |
| D4 | **What accuracy repairs** | A formula that loses digits; a constant that is not its source's; a search that answers a different question from its documentation. **So the planet stations and the Moon's rise and set are repaired** (S1, S2). Methods documented as approximate stay as they are and are measured: Meeus's eclipses, refraction, linear proper motion | Porting S1 and S2 as they are, with the repair in 2.1 |
| D5 | **Table accuracy** | **The same terms as 1.1.0** (0.05–0.5″ truncation), regenerated from the IMCCE, Paris and ERFA originals at pinned hashes and compared with 1.1.0's, term by term | Keeping more terms: better values, but 2.x work, and it would hide a porting error |
| D6 | Names | `jyotish_*` functions, `Jyotish*` structs, `_jyotish_*` private, `JYOTISH_*` constants. Modules whose names carry meaning keep them: `jyotish_moon_longitude` | — |
| D7 | **Bundle** | **One**, `dist/jyotish.cyr`, with `meeus` and `jpl` always in it. Dead-code elimination drops what a consumer does not call (§4) | A bundle per feature |
| D8 | `logging` | `-D JYOTISH_LOGGING` with sakshi: 1.1.0's 17 spans and 5 events. `JYOTISH_LOG` keeps its name and its `warn` default | — |
| D9 | **Bridges** | `orbital` (falak) is a reserved name in 2.0.0 and returns as a bridge after the audit, on falak 2.x. Its 5 functions and 13 tests wait with it | Porting it now: against the maintainer's order |
| D10 | Errors | `JYOTISH_ERR_*` codes: 1.1.0's five in order, then the port's own. A `JyotishError` record carries the message, with 1.1.0's text byte for byte | Codes with no text |
| D11 | JSON | Hand-written codecs, byte-compatible with 1.x both ways, for all 16 types | `#derive` |
| D12 | Math | ganita's correctly rounded tier behind `_jyotish_*` wrappers. It covers everything 1.1.0 calls. Same bits on three targets | The builtins, which differ between targets |
| D13 | Vectors, matrices, tuples past 3 values | Records passed by pointer, results through out-pointers. No hisab | hisab's types |
| D14 | `light_time_correction`'s closures | `cb(ctx, call)` with two parameters, as falak's ADR 011 | More parameters: capturing closures fail on Windows past three |
| D15 | `SpkFile`'s `Mutex` | No lock: one open kernel belongs to one thread, and the documentation says so | A lock on every evaluation |
| D16 | New features | None fold into 2.0.0 | — |
| D17 | Git and spec | The maintainer does all git. `cyrius port` moves Rust to `rust-old/`; its facts are recorded at M0, so it can be deleted after 2.0 | — |
| D18 | Pin | cyrius 6.7.24, following releases through the port | — |

---

## 3. Accuracy

### 3.1 The gates

1. **Truth, on the model.** The exact mathematics each function documents, on the same inputs, at 256 bits. The model must be within
   `K · (1 ulp + the input spread)`. K starts at falak's 16; P4 confirms it, and it is never raised for one function.
2. **Bits, on the port.** The port equals the binary64 model at 0 ulp on x86_64 ELF, x86_64 PE and aarch64.
3. **Sky, on the port.** Apparent places against DE441, held to the accuracy 1.1.0 documents: 0.04″ rms for the Sun and Moon, 0.11″ or
   better for the planets to Neptune, under 1″ for Pluto from 1992 to 2026. Event times against Horizons and published almanacs.

The truth of a **series** is the same series summed exactly. How far the series is from the sky is the third gate's question.

### 3.2 Conflicts found so far

Measured 2026-12-20 with scratch Python: 1.1.0's formulas as read from its text, against MPFR, and its own tables evaluated
directly. No Rust ran. **P4 repeats this over every function**, so the list will grow.

**Searches that answer the wrong question**

| # | Where | What 1.1.0 does | Measured | Repair |
|---|---|---|---|---|
| **S1** | `next_station`, `next_retrograde_station` | zeroes a difference taken over two days, not the planet's rate | **Mercury up to 17.5 minutes off, 9.3 on average** (14 stations from 2024); Venus 3.9 and Mars 2.5 at worst. The documented tolerance is 0.1 s | the zero of the rate itself. `daily_motion` documents its step, so it stays |
| **S2** | `rise_set_transit`, the Moon | interpolates three daily places | **up to 8 s off at the equator, 10 s at 45°, 29 s at 60°** (about 120 events each) | the place at the moment. Meeus's chapter also gives the altitude from the Moon's real parallax, where 1.1.0 uses the mean 0.125° |

**Formulas and constants**

| # | Where | What 1.1.0 does | Measured | Repair |
|---|---|---|---|---|
| F1 | `physical::elongation`, `elongation_from_sun` | `acos` of a dot product | 7.5e-4″ at 1e-6° from the Sun, 1.6e-5″ at 1e-4° and opposite it | `atan2` |
| F2 | `physical::phase_angle`, planets | `acos` of the law of cosines | 4e-3″ at 1e-5° from the line for Jupiter, 2e-4″ at 1e-3° for Pluto | `atan2` of the two vectors |
| F3 | `ecliptic_to_equatorial` | `asin` for the declination | 2.7e-3″ at 1e-7° from the pole | `atan2` |
| F4 | `apparent_diameter` | a rounded 206265, and small angles | 5e-3″ for the Sun, 6e-3″ for the Moon | `2 asin(R/d)`, exact constant |
| F5 | `annual_aberration` | Meeus 23 with e and the perihelion frozen at J2000 | 0.003″ now, 0.01″ in 1900, 0.05″ in 1500 | the source's terms in T |
| F6 | `light_time` | c = 173.14463272 au/day | 2.6e-10 relative from the exact definition | c · 86400 / au |
| F7 | **To check**: `topocentric_moon` | `tan β` at the ecliptic poles, which `ecliptic_to_equatorial` already avoids | not measured | the same form |
| F8 | **To check**: ΔT before 1955 with ELP/MPP02 | Espenak and Meeus fit a lunar acceleration of −26″/cy²; the theory's is near −25.86 | about 50 s at year 0 by their own correction, inside ΔT's uncertainty there | decide with the sources open, at P3 |

**Measured and found good:** Placidus cusps converge at every latitude up to the polar limit, in at most 70 of the 200 passes allowed,
to 4e-7″.

---

## 4. The tables: proven in scratch

This was the one thing that could have stopped the port, so it was tried first.

| Question | Answer, 2026-12-20 at cyrius 6.7.24 |
|---|---|
| Do they compile as float literals? | **No.** `too many distinct float literals`: the compiler allows 16,384 in one compile |
| As 64-bit patterns, read through a `*f64`? | **Yes.** All 38,896 terms in 0.56 s, every bit equal to the decimal's, on three targets |
| Does the arithmetic hold? | Saturn's TOP2013 series, 7,085 terms: **78 of 78 sums equal an independent Python model to the bit**, on three targets |
| What does a consumer carry? | 715 KB with every table. **24 KB when it uses the Earth's alone** |
| Any warning? | `large static data` past 128 KB. It is an advisory; the gate allows it once, by name, in builds that use the big tables, as bhava's did |

Generated files carry each value's decimal beside its pattern in the generator's record, never by hand. The three table generators for
TOP2013, ELP/MPP02 and VSOP87 are Python already, but they write Rust, and TOP2013's needs numpy, which this host lacks. They are
rewritten on the standard library and write Cyrius.

---

## 5. Milestones

Every part ends with the full gate run, a summary and a request to commit.

| Milestone | Modules | Code lines | Unit tests |
|---|---|---|---|
| **M0 Prep** | §6 | — | — |
| **M1 Foundation** | math wrappers, owned memory, JSON parts, `error`, `logging`, `num`, `planet`, `coords` | 265 | 17 |
| **M2 Time and frames** | `calendar`, `delta_t`, `nutation` with IAU 2000A, `frames` | 864 | 68 |
| **M3 Theories** | `vsop87`, `top2013`, `elp2000` | 485 | 22 |
| **M4 Positions** | `sun`, `moon`, `planetary`, `aberration`, `apparent`, with the Meeus forms. **The sky gate opens** | 807 | 43 |
| **M5 Observer and chart** | `star`, `refraction`, `parallax`, `physical`, `zodiac`, `house`, `aspect` | 824 | 102 |
| **M6 Events** | `event`, `phase`, `transit`, `phenomena`, `riseset`, `eclipse`. S1 and S2 | 1,203 | 92 |
| **M7 JPL kernels** | `jpl`, with fuzzed headers, summaries and records | 677 | 14 |
| **M8 Release 2.0.0** | integration tests, examples, migration guide, bench twins, release workflow; `VERSION` on the maintainer's word | — | — |
| **2.1.0 The bridge** | `orbital`, on falak, after the audit (D9, [ADR 008](../adr/008-orbital-bridge-on-falak.md)) | 94 | 13 |

M5 and M7 need only M4, so either can come first. falak, of nearly the same size, took 22 parts; expect 22 to 25 here.

---

## 6. M0

1. **Scaffold.** `cargo clean` first: `target/` is 3.8 GB and `cyrius port` would move it. Then `cyrius port .`. Its dry run moves the
   Rust tree and both workflows to `rust-old/` and keeps `CLAUDE.md` and `VERSION`. By hand: `BENCHMARKS.md`, `docs/roadmap.md`, the
   Rust scripts, and `.claude/worktrees/falak`, a tracked link to an absolute path that makes takumi refuse the source archive.
2. **Documents.** `CLAUDE.md` with Cyrius rules; ADRs for the port, the divergence register, the gates, JSON and the tables;
   `state.md`.
3. **Oracle.** falak's `scripts/oracle/` re-pointed, with pinned downloads of the original theories, ERFA and Horizons.
4. **Probes**, each recorded in `port-parity.md`:

| # | Question |
|---|---|
| P1 | The language forms jyotish needs, and §4 again as a gated script |
| P2 | ganita's correctly rounded tier over jyotish's arguments |
| P3 | Every constant, polynomial and table against its source, F5, F6 and F8 among them |
| P4 | The truth model over every function. Confirms K, §3.2, and finds the rest |
| P5 | 1.x's JSON for 16 types, byte for byte |
| P6 | The cost of each bench before any module is written |
| P7 | Every accuracy 1.1.0 documents, against DE441 and ERFA |

5. **Gates.** `scripts/gates.sh` green, and failing on planted faults.

**P3, P4 and P7 report to the maintainer before any module is written.** A repair that changes an API or a method comes back first.

---

## 7. Risks

| Risk | Handling |
|---|---|
| The model and the port share a misreading of 1.1.0 | the truth comes from the sources, not from Rust's text; DE441 and the 404 tests are independent |
| A source has moved or changed | sha256 pins; until it is found, 1.1.0's own tables are the record, marked unaudited |
| Speed. A correctly rounded cosine takes about 62 ns (falak's P6), so one evaluation of the 840-term Mars series costs about 50 µs in cosines alone, and `next_opposition` makes hundreds | measured by P6 and never gated. TOP2013 and ELP need few cosines by design |
| S1 and S2 move values a consumer has pinned | a register row and a migration note each; 1.x stays on crates.io |
| A hostile kernel file | bounds checked on every offset before a read, as 1.1.0 does; fuzzed under `--poison` |

## 8. Upstream

| # | Upstream | Request | Existing issue | Stand-in | Status |
|---|---|---|---|---|---|
| L1 | cyrius | a higher or growing limit on distinct float literals (`_FLIT_CAP`, 16,384) | none found | 64-bit patterns (§4) | not filed: waiting for the maintainer's word |

## 9. After 2.0.0

In the maintainer's order: the audit and its repairs; then bridges, with `orbital` on falak first; then consumers. The zugot recipe
still names 1.0.0.

**Worth knowing for consumers:** bhava's roadmap lists nakshatra lookup and quincunx aspects as done in jyotish. 1.1.0 has neither.
They would be new features for 2.x.

## 10. Decision record

- **2026-12-20**: the maintainer set the goal (quoted at the top). The sibling ports and 1.1.0 were read, the tables were proven in scratch
  (§4), and this plan was drafted.
- **2026-12-20**: the maintainer accepted D1–D18 and opened M0 ("Accept all, start M0"). Part 1, steps 1 and 2 of §6, is recorded in
  `state.md`. It corrected one line of this plan: kiran does depend on jyotish.
- **2026-12-20, P1 and P2** (part 2): D12's, D13's and D14's forms and the tables of §4 hold on three targets, and ganita's functions match
  MPFR over jyotish's arguments. No decision changed.
- **2026-12-20, P3 and P7** (part 3): every table is its publisher's. F4 to F6 and F8 hold, S1 and S2 are confirmed against DE441, and seven conflicts are
  new: the star catalogue, the Sun's rise and set, a precession cut short, VSOP87D's truncation, and three groups of rounded numbers. They are rows A1–A11 of
  [ADR 002](../adr/002-port-api-divergences.md). The maintainer accepted A3–A11 the same day ("Accept all, go on");
  A10 amends D5: VSOP87D gets the terms its documented 0.1″ needs.
- **2026-12-20, P4, P5 and P6** (part 4): K stands at 16 over 278 cases. F1, F2, F3 and F7 are confirmed (A16), and four conflicts are new: the equinox of a planet's
  retarded place (A12), the light-time loop (A13), Placidus (A14) and greatest elongations (A15). A7 needs a date argument (API row 17). JSON holds on three targets.
  The maintainer accepted A12–A16, a planet's own parallax in A5, A10's count and API rows 17 and 18 the same day ("accept").
- **2026-12-20, the gates** (part 5): `scripts/gates.sh`, which CI runs, with surface parity and the ledgers. No decision changed. D6's names for the nine
  functions whose names clash are in [ADR 002](../adr/002-port-api-divergences.md).
- **2026-12-21, M8 is complete**, and `VERSION` is 2.0.0 by the maintainer's word: every item, test, example and bench of 1.1.0 ported or dropped by a row of ADR 002, the
  guides, the examples and the release workflow. The zugot recipe and the agnosticos page follow the tag; then the audit of 2.0.0, its repairs, and the bridges.
- **2026-12-21, the audit of 2.0.0** found sixteen things, and all are repaired in two parts; `VERSION` is 2.0.1 by the maintainer's word. ADR 002 has rows 22 and 23
  and A17 to A24 of it, and row 20 widened, each accepted the same day. No decision changed. The bridges come next, in 2.1.0, those alone whose library is in Cyrius.
- **2026-12-21, 2.1.0's bridge**: `orbital`, on falak 2.1.1, by [ADR 008](../adr/008-orbital-bridge-on-falak.md), with rows A25 and A26. The maintainer accepted it
  the same day ("Accept, start part 1"). D9's hold ends. It is the only bridge: no other library's roadmap expects one of jyotish.
- **2026-12-21, 2.1.0**: the bridge is done in two parts, and `VERSION` is 2.1.0 by the maintainer's word. Nothing of 1.1.0 is held now; no decision changed.
  Consumers come next.
