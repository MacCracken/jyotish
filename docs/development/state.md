# jyotish — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences, process and procedures (durable); this file is **state**
> (volatile).

## Version

**2.1.0** in `VERSION`, since 2026-12-21: the port of the Rust crate 1.1.0 (tag `1.1.0`, commit 4d9269c, crates.io 2026-12-13), which is the last
Rust release and the port's functional spec, with the repairs of its [audit](../audit/2026-12-21-audit.md) and the bridge to falak
([ADR 008](../adr/008-orbital-bridge-on-falak.md)).

## Port progress

The plan of record is [`jyotish-port-plan.md`](jyotish-port-plan.md); its decisions D1–D18 are in
[ADR 001](../adr/001-cyrius-port-rust-spec-accuracy-reference.md).

| Part | Status |
|---|---|
| M0 part 1: the freeze, the scaffold, the manifest, the documents and ADRs 001–007 | done 2026-12-20 (9ec69f3) |
| M0 part 2: the oracle core, the recorded spec facts; P1 (language forms and tables), P2 (ganita's functions) | done 2026-12-20 (3aa9dce) |
| M0 part 3: the published sources at pinned hashes; P3 (constants and tables), P7 (documented accuracy against DE441 and ERFA) | done 2026-12-20 (1c2036e); A3–A11 accepted the same day |
| M0 part 4: the truth model and P4 (every function; confirms K), P5 (JSON), P6 (cost) | done 2026-12-20 (ada1a0b); all its proposals accepted the same day |
| M0 part 5: `gates.sh`, the ledgers, planted faults; CI runs the gates | done 2026-12-20 (a758ea8) |
| M1 part 1: the math primitives, `num` and `coords`, the bundle | done 2026-12-20 (3ab9853) |
| M1 part 2: `error`, JSON, owned memory, `planet` | done 2026-12-20 (27d4033) |
| M1 part 3: `logging`; the gate and CI in minutes | done 2026-12-20 (ad8632d) |
| M2 part 1: `calendar` and `delta_t` | done 2026-12-20 (6cc1e13) |
| M2 part 2: `nutation` with IAU 2000A | done 2026-12-20 (c8fd4a9) |
| M2 part 3: `frames` | done 2026-12-20 (ee0c273) |
| M3 part 1: `vsop87` | done 2026-12-20 (f0147d0) |
| M3 part 2: `top2013` | done 2026-12-20 (ba30e2f) |
| M3 part 3: `elp2000` | done 2026-12-20 (1445152) |
| M4 part 1: `sun` and `moon` | done 2026-12-20 (e8ddc1b) |
| M4 part 2: `planetary` | done 2026-12-20 (9740f00) |
| M4 part 3: `aberration` | done 2026-12-20 (6ad55d6) |
| M4 part 4: `apparent`, the sky gate | done 2026-12-20 (75e9c56) |
| M5 part 1: `star` and `refraction` | done 2026-12-20 (59b0f94) |
| M5 part 2: `parallax` and `physical` | done 2026-12-20 (412be06) |
| M5 part 3: `zodiac` | done 2026-12-20 (b910998) |
| M5 part 4: `house` and `aspect` | done 2026-12-20 (d3e2f87) |
| M6 part 1: `event` and `phase` | done 2026-12-20 (e4cd047) |
| M6 part 2: `transit` | done 2026-12-20 (7df8e5c) |
| M6 part 3: `phenomena` | done 2026-12-20 (d9b5468) |
| M6 part 4: `riseset` | done 2026-12-20 (ace7190) |
| M6 part 5: `eclipse` | done 2026-12-20 (0f36623) |
| M7: `jpl` | done 2026-12-21 (ea6d9c4) |
| M8 part 1: the integration tests, the documentation examples, the completeness checks | done 2026-12-21 (d4845fb) |
| M8 part 2: the documents, the release workflow and its rehearsal | done 2026-12-21 (c122192). **M8 is complete**, and with it the port |
| `VERSION` 2.0.0, by the maintainer's word | done 2026-12-21 (c0000f1), tagged and released |
| 2.0.1 part 1: the audit of 2.0.0, and the repairs of memory and of what is not finite | done 2026-12-21 (786340d) |
| 2.0.1 part 2: the repairs of the searches and the houses | done 2026-12-21 (d7263e1); A19–A24 and row 20 accepted the same day |
| `VERSION` 2.0.1, by the maintainer's word | done 2026-12-21 (6a5c03c), tagged and released; its files checked against the tag |
| 2.1.0 part 1: the orbital bridge's truth and model, falak 2.1.1 vendored, its golden rows and its measures ([ADR 008](../adr/008-orbital-bridge-on-falak.md)) | done 2026-12-21 (10787cd) |
| 2.1.0 part 2: `src/orbital.cyr` as `dist/jyotish-orbital.cyr`, its suite on three targets, the sky gate's two-body bounds, the documents | done 2026-12-21 (db477a9) |
| `VERSION` 2.1.0, by the maintainer's word | done 2026-12-21, to be committed and tagged |

The split of M0 into parts follows the sibling ports. **P3, P4 and P7 report to the maintainer before any module is written** (plan §6).

### 2.1.0 part 2, 2026-12-21

- **The bridge**: `src/orbital.cyr`, `[lib.orbital]`, as `dist/jyotish-orbital.cyr`, 185 lines on falak's public names alone. `cyrius distlib --all` writes it and exits 1,
  since it does not compile alone; `--check` passes, and the gate reads that both bundles are current.
- **The bits**: `tests/orbital.tcyr` replays the 806 golden rows through falak's own code, all at 0 ulp on ELF, with `--bounds`, on aarch64, on PE and with the spans,
  at the first run. With them are 1.1.0's 13 tests and 5 examples, and the port's own: one model by two solvers, A26's 46 s, the NaNs, the refusals, and every body at
  sixteen dates. 50 checks.
- **The sky gate** holds the bridge's places on P7's 920 dates of each planet to DE440's geometric ones, within `TWO_BODY`, fixed from what it gives: 37″ at worst for
  Mercury to 634″ for Jupiter. The sky run takes 7 s.
- **Nothing is held**: surface parity 373 of 373, the test ledger 566 of 567 with one not carried (row 14), the literals with A26's and falak's, and ADR 002's row 12 says
  what the bridge became. The scripts lose what they had for a held module.
- **The documents**: the migration guide's section, run by `doc_code.py` in a consumer's order, falak's bundle first; `docs/examples/orbital.cyr`, on the three
  targets; the README, the architecture, the benchmarks, the CHANGELOG. The gate passes, 76 steps in 194 s.

### 2.1.0 part 1, 2026-12-21

- **[ADR 008](../adr/008-orbital-bridge-on-falak.md)** is accepted, with rows A25 (falak's μ☉, DE440's) and A26 (the period by Kepler's third law). It is the one bridge: no
  other library's roadmap expects one of jyotish, and none waits for a port.
- **falak 2.1.1 is vendored**: `[deps.falak]`, optional, and `[features] orbital`. `lib/falak.cyr` is the tag's bundle, pinned at 972837d, and `cyrius deps --locked`
  passes without the feature. A probe built one program on both libraries: no name clashes, the same digits on three targets.
- **The model and the truth**: `model/falak.py`, falak's functions written again, which none of 16,000 calls tells from falak's own model; `model/orbital.py`, the
  bridge by 1.1.0's text; and the truth from the definitions. 19 cases, none past K = 16. 1.1.0's own period and speed fail it, by A26 and A25.
- **The golden rows**: `tests/golden/orbital.tsv`, 806, which the bridge's suite replays through falak's code.
- **The records** are written again: the truth gate in full, 297 cases and 146,866 rows, none past K = 16; the planted faults, 667 literals and none
  unexplained; and P2's, whose input `cyrius.lock` now pins falak. The gate passes, 70 steps in 211 s.
- **Against DE440** the two-body places are 0.85′ to 13.8′ at most over 1850–2050; 1.1.0 says up to about 10′. The numbers are in
  [`port-parity.md`](port-parity.md).

### 2.0.1 part 2, 2026-12-21

- **Findings 9 to 16 are repaired**, and with them all sixteen of the [audit](../audit/2026-12-21-audit.md)'s: rows A19 to A24, and row 20 for every search. The maintainer
  accepted them the same day.
- **`src/search.cyr`** has what the searches share: where one begins, and how a curve that turns back beside its target is seen and followed.
- **The windows are measured**: every pair of the nine bodies over 12,000 years, every five days. The longest wait is 1.23 of the period seen from the Earth, for Venus and Mars;
  the window is 1.3.
- **The truth gate asks two things more**: that a search's event is the first (`truth/first.py`), and whether a body that only just clears the horizon is up
  (`truth/presence.py`). Both fail on 2.0.0's model.
- **Eclipses have limits now**, the years −55,502 and 25,501, where Meeus's eccentricity of the Earth's orbit passes zero.
- `tests/searches.tcyr`, on the bundle: 15 of its 17 assertions fail on 2.0.0.

### 2.0.1 part 1, 2026-12-21

- **The release holds**: 2.0.0's files match their checksums, its bundle is the tag's and its tarball is the tag. The zugot recipe is drafted in
  [`drafts/zugot-jyotish.cyml`](drafts/zugot-jyotish.cyml) and builds and installs offline from the published tarball. It goes to zugot with 2.1.0, by the maintainer's word.
- **The [audit](../audit/2026-12-21-audit.md)** found sixteen things, each reproduced on the published bundle. The worst is a heap overflow, when one `JyotishBuf` is used for
  one kind of element after another. Eight are repaired here; the other eight, in the searches and the houses, are part 2's.
- **The buffers count bytes** now. `tests/buffers.tcyr` uses one buffer for everything in every order; on 2.0.0 it crashes.
- **A success holds finite numbers** (ADR 002 row 22), by one check in `error.cyr` that every result for a date goes through. `tests/finite.tcyr` asks 20 functions for every
  body at sixteen dates, 3,840 calls; on 2.0.0, 1,252 of them are not sound.
- **Two accuracy rows**: A17, the Moon from a place on the Earth, up to 0.12″, where the truth gate's own formula had the slip too; and A18, the last digits of a small
  separation. The maintainer accepted rows 22, 23, A17 and A18 the same day.
- **falak and tara had the overflow's line too**, and are repaired in falak 2.1.1 and tara 2.1.2, both of 2026-12-21.

### M8 part 2, 2026-12-21

- **The [migration guide](../guides/migration-2.0.md)** is written from ADR 002, and the [starting guide](../guides/getting-started.md) and the README are 2.0.0's. The README's
  accuracy table is what the sky gate measures, in place of 1.1.0's 40 dates.
- **Two [examples](../examples/)**, the two programs of 1.1.0's documentation: a day's sky, and a JPL kernel. Their `.expected` files come from the model (`emit/examples.py`),
  and the gate builds and runs both on the three targets. `scripts/doc_code.py`, falak's, builds and runs the 10 pieces of Cyrius in the README and the guides.
- **`release.yml`** is falak's now: the locked `lib/`, the bundle's check, a changelog section that must be there, and the source, the bundle and their checksums as assets.
- **The release was rehearsed** in a scratch repository with the version at 2.0.0: each step of the workflow but the toolchain's install and the upload; three refusals, of
  a tag that is not `VERSION`, a bundle that is not `src/`'s, and a tag without a changelog section; the zugot recipe's build, check and install from the tarball with no
  network; and a program that takes the bundle through `cyrius deps` by the guide's manifest, on ELF and aarch64, and with the spans in.
- No file of `src/` changed.

### M8 part 1, 2026-12-21

- **All of 1.1.0's tests are accounted for**: of 404, 390 are ported, 13 wait with the falak bridge and one is not carried (ADR 002 row 14). So are its documentation
  examples, 109 of 114 with 5 of the bridge's, and all 49 benches.
- **`tests/integration.tcyr`** has the 24 tests of `tests/integration.rs`, and **`tests/documentation.tcyr`** the 109 examples, each asserting what it asserted there. Both
  include `dist/jyotish.cyr` alone and call public names alone, as a consumer does, and `hygiene.sh` holds them to it.
- **Two say more than 1.1.0's do**: at 70° N on June 21 the Sun neither rises nor sets, where 1.1.0's test lets it do either; and the README's day, 2026 March 20,
  is held to the published times of that equinox, full Moon and lunar eclipse. The example of a JPL kernel, which 1.1.0 only compiles, runs on DE440.
- **The gate asks for all of it now**: surface parity, the test ledger and the literals run with `--complete`. `literals.py --complete` reads the generated files too, and
  each of the 33 literals of 1.1.0 that the port has not has its reason in `DROPPED`: an accuracy row of ADR 002, or where it went. A reason that is out of date is an error.
- No file of `src/` changed.

### M7, 2026-12-21

- **Every module of 1.1.0 but the falak bridge is ported**: 373 of 373 items of its surface have their names or an ADR 002 row, 22 of them M7's. It took one part.
- **`src/jpl.cyr`**: the reader of NAIF's SPK kernels, both byte orders and types 2 and 3; the state of any body in one from any other; and the apparent place of a body by
  vectors, as the IERS Conventions and SOFA have it. 1.1.0's `daf.rs` is in it.
- **An open kernel holds a file and its own memory**: `jyotish_spk_file_init`, `_open` and `_drop`. It belongs to one thread (ADR 002 row 14), so 1.1.0's test that its
  type is `Send` and `Sync` is the one test not carried; the ledger names the row. A failed `_open` leaves an open kernel as it was.
- **A file's bytes are not trusted**: every place is checked against the file's length first, and a list of summary records that comes back on itself is found without
  memory of its own, by Brent's method, with the same record in the message as 1.1.0's.
- **The bits gate**: 49,633 rows, 5,189 of them `jpl`'s and 14 its constants. 2,572 open a kernel, whole or damaged; JPL's DE440 itself is among them, asked for 391 states
  and 190 places. The parity harness takes 512 tokens a side now, for a kernel of 50 segments.
- **Fuzzing**: `tests/jpl.fcyr`, 20,000 kernels damaged in up to four places or cut, under both poison modes: 11,214 opened, 49,809 states and places given, nothing broken.
- **Against Horizons**, with DE440 (`tests/jpl_de440.tcyr`): the planets' states to 1 mm, and the apparent places of the Sun, the Moon, Mercury, Venus and Mars to 0.66 mas
  rms and 1.96 at most, as 1.1.0 documents. The suite reads the kernel where `published.py --fetch` puts it, or the one `JYOTISH_SPK` names; without either it says so.
- **Not tested**: the read that is asked again after a signal (`EINTR`), which a regular file does not give.

### M6 part 5, 2026-12-20

- **M6 is whole**: 101 of 101 items of its surface, its 92 tests and its 11 benches. All 49 of 1.1.0's benches have their twins now.
- **`src/eclipse.cyr`**: the next solar and lunar eclipse, the eclipses of a year, and an eclipse with its words and its JSON, by Meeus's chapter 54 as 1.1.0 has it.
  What P7 measured against NASA's canon is in the module's head (A11).
- **The Moon's distance is worked out for a central solar eclipse alone**, the only one whose magnitude needs it; 1.1.0 does it for every lunation it looks at. So
  `next_solar_eclipse` takes 3.2 µs and `next_lunar_eclipse` 1.7 µs, where 1.1.0's record has 26 µs and 11 µs, with the same bits as the model.
- **A year's eclipses are an owned array** (ADR 002 row 7), made whole before it is filled, so memory that is refused leaves the caller's as it was. A year has four
  to seven, by a count of every fourth year from −1000 to 3000.
- **The bits gate**: 44,430 rows, 663 of them `eclipse`'s, 196 the enum's and the record's JSON and 4 constants. **Tests**: 1.1.0's 16, what is refused, and the
  record's JSON cut short at every byte and refused memory at every point.

### M6 part 4, 2026-12-20

- **`src/riseset.cyr`**: when any body rises, culminates and sets on a day of UT. The part of the port that moves the most values: apparent places every six hours of
  the day itself, the polynomial through the five, and the altitude from the body's own parallax (A2, A5), where 1.1.0 has geometric places at three midnights and one
  mean altitude for the Moon.
- **It holds to its own places**: over February 2024 at Greenwich each of the Moon's rises and sets is within 2e-6° of the horizon and each transit within 3e-6° of the
  meridian, by her place at that very moment. 1.1.0's tests ask 0.03° and 0.13°; the port's ask 1e-5°.
- **An event that does not happen is a flag of 0** (ADR 002 row 6): `has_rise`, `has_transit` and `has_set`, each before its time.
- 1.1.0's event of a day that has to be looked through, at trace, is tested with its fields. The Moon's mean altitude has no twin (`gen.py`'s `REPLACED`).
- **The bits gate**: 43,567 rows, 198 of them `riseset`'s and 7 constants. **Tests**: 1.1.0's 11, and what is refused. **Bench**: `sun_rise_set` takes 193 µs, ten
  times 1.1.0's 20: it is five apparent places with their nutation, where 1.1.0's is three geometric ones. P6's floor is 172 µs.

### M6 part 3, 2026-12-20

- **`src/phenomena.cyr`**: a planet's elongation from the Sun, east or west, its next greatest elongation, station, opposition and conjunction, and the event with its
  JSON.
- **A greatest elongation is where the elongation's rate is zero** (A15), and a station where the longitude's is (A1). The elongation itself is by `atan2` (A16). The
  golden-section search has no twin, so its cap of passes, `BISECT_ITERS`, is not generated: `gen.py`'s `REPLACED` says why.
- **Little of it is new**: the rate and the callback of a station are `transit`'s, the lead in longitude `event`'s, and the angle between two directions `physical`'s.
- **After a NaN**, Mercury, Venus and Mars have a station at a NaN, as in 1.1.0, whose test for a change of sign lets a NaN through. The other searches refuse it.
- **The bits gate**: 43,362 rows, 175 of them `phenomena`'s, 16 `stations`'s, 196 the enum's and the event's JSON and 2 constants. **Tests**: 1.1.0's 22, what is
  refused, and the event's JSON cut short at every byte and refused memory at every point. **Benches**: `elongation_from_sun` takes 122 µs,
  `next_greatest_elongation_mercury` 15.2 ms and `next_opposition_mars` 34 ms, 5 % to 12 % over P6's floors.

### M6 part 2, 2026-12-20

- **`src/transit.cyr`**: a body's daily motion and state, its next entry into a sign, forward or back, and its next retrograde station.
- **A station is where the rate is zero** (A1): the central difference of the fourth order over an eighth of a day. 1.1.0's, over two days, is off by up to 17 minutes
  for Mercury. `_jyotish_longitude_rate` is there for `phenomena`'s stations too. `daily_motion` documents its two days, so it stays as it was.
- **1.1.0's `next_ingress` can hang.** At a JD so large that a step leaves it as it is, 9e15 for the Sun, its loop never ends. The port refuses there (ADR 002 row
  20). The model has the loop as 1.1.0 does, so `tests/transit.tcyr` has the case and the golden rows do not.
- **The generator** makes `transit` and `station` side by side, and asks for the outer planets' stations some weeks before them, so the whole corpus takes 19 s.
- **The bits gate**: 42,973 rows, 333 of them `transit`'s, 139 `station`'s, 55 `MotionState`'s JSON and one constant. **Tests**: 1.1.0's 14, and what is refused.
  **Benches**: `daily_motion_mars` takes 518 µs and `next_ingress_mars` 2.4 ms, 3 % and 4 % over P6's floors.

### M6 part 1, 2026-12-20

- **The first searches.** Each steps along until its target is passed, then finds the moment with `_jyotish_find_root` to 1e-8 day. The function searched is a
  callback with a context, and a theory's refusal inside it comes back to the caller with its message, as Rust's `?` brings it.
- **`src/event.cyr`**: the next equinox or solstice, the four of a year, and the next conjunction or opposition of any two bodies. June 1962's solstice is Meeus's to a
  minute, and Jupiter and Saturn meet on 2020 December 21.
- **`src/phase.cyr`**: the Moon's elongation, her phase, the next of each phase and of all four, and Brown's lunation number.
- **Four of anything is the caller's array**: `seasons_of_year` fills four f64s in the order of `JyotishSeason`, and `next_four_phases` four records. 1.1.0's `Vec`s
  there always hold four, so the port takes no memory for them (ADR 002 row 7).
- `coords` gains `_jyotish_half_turn`, the short way round, which both modules and those to come share. The spans of `seasons_of_year` are tested with those of its
  four searches inside.
- **The generator** makes the new searches in 20 s, six modules at a time. Two outer planets take thousands of steps of the model to meet, so their rows ask from some
  months before.
- **The bits gate**: 42,445 rows, 174 of them `event`'s, 134 `synodic`'s, 506 `phase`'s, 110 the two enums' JSON and 3 constants. **Tests**: 1.1.0's 12 and 17, and
  what is refused. **Benches**: `next_full_moon` takes 1.2 ms, as 1.1.0's does, `next_vernal_equinox` 287 µs and `lunar_phase_angle` 91 µs.

### M5 part 4, 2026-12-20

- **M5 is whole**: 102 of 102 items of its surface, its 102 tests and its ten benches.
- **`src/house.cyr`**: the Ascendant, the Midheaven and the twelve houses by Placidus, Equal, Whole Sign and Porphyry. Placidus's cusps are found by Newton's method
  (A14), so they are thirds of their own arcs to 1e-10°, where 1.1.0's test asks 1e-6°.
- **`compute_houses` is the first of 1.1.0's `#[instrument]` functions to land**: its span closes on every way out, and the event of a cusp that is not found is
  1.1.0's, both tested. Only a sidereal time or a latitude that is not finite brings it.
- **`src/aspect.cyr`**: the five aspects, their orbs and strengths. The pairs of 1.1.0's `&[(AspectKind, f64)]` are records, `JyotishAspectOrb`, passed with their
  count (ADR 002 row 4); a list of aspects is an owned array of `JyotishAspect` (row 7).
- `owned` gains `_jyotish_buf_name`, an enum's Display, which `planet`, `zodiac` and `aspect` share.
- **The bits gate**: 41,518 rows, 1,146 of them `house`'s, 902 `aspect`'s and 112 the two enums' JSON. **Tests**: 1.1.0's 13 and 14, and what is refused. **Benches**:
  `placidus_houses` takes 3.6 to 3.8 µs, as 1.1.0's does, `whole_sign_houses` 750 ns and `find_all_aspects` 145 ns.

### M5 part 3, 2026-12-20

- **`src/zodiac.cyr`**: the twelve signs with their elements, modalities, names and JSON, a longitude's tropical and sidereal sign, and the Lahiri ayanamsa, mean and
  true. No accuracy row touches it: its values are 1.1.0's formulas on correctly rounded functions.
- **A number that is no sign** has the place, element and modality −1 and a NaN for a cusp, since those four functions give no code (ADR 002 row 8). `JYOTISH_SIGNS`
  is an array, as 1.1.0's `SIGNS` is, and the library itself never reads it.
- **What a sign is comes from 1.1.0's comments**: the golden rows of the elements, modalities and cusps are read off the documentation of the three enums, not
  worked out as the code does.
- **The bits gate**: 39,358 rows, 919 of them `zodiac`'s, 179 the three enums' JSON and 2 constants. **Tests**: 1.1.0's 14, and what is refused. **Bench**:
  `sidereal_sign` takes 8.7 µs, nearly all of it the nutation, where 1.1.0's record has 3.6 µs.

### M5 part 2, 2026-12-20

- **`src/parallax.cyr`**: the observer on the WGS-84 ellipsoid, its flattening in full (A8), the horizontal parallax, and the Moon's place from the ground, by her
  vector less the observer's (A16). At the Moon's own latitudes it is within 3e-6″ of 1.1.0's, and that is the flattening's.
- **`src/physical.cyr`**: the apparent diameter as the angle the globe fills (A8), which is 0.005″ more than 1.1.0's for the Sun and 0.004″ for the Moon at J2000.0;
  the elongation and the phase angle by `atan2` (A16); and the lit part of the disk.
- `sun` gains `_jyotish_sun_direction`: the Sun's longitude and latitude, to the bit, with the Earth's longitude summed once and not twice.
- **The bits gate**: 38,258 rows, 617 of them `parallax`'s, 823 `physical`'s and 4 new constants. **Tests**: 1.1.0's 9 and 23, and what the port refuses: a number
  that is no body, and an infinite date from Jupiter on. 1.1.0 has no bench for either module.

### M5 part 1, 2026-12-20

- **`src/star.cyr`**: the 58 navigational stars, a star's place with its proper motion, its Display and its JSON. The catalogue is generated in
  `src/star_tables.cyr`, places and motions from the new Hipparcos reduction (A3): Diphda is where it is, 3.8° from 1.1.0's.
- **A reference into the catalogue is a star's number**: `jyotish_find_star` gives a flag and the number (row 6), `jyotish_brightest_stars` an owned array of them
  (row 7), and `jyotish_navigational_star` the star. That one takes no memory: its texts are borrowed from the program, which a `JyotishBuf` with a capacity of 0
  and a pointer now means. Dropping it frees nothing, and `jyotish_star_clone` gives a star that owns its texts.
- **`JyotishStar` is the first type here with text in it**, so `json` has serde's string escapes now. It reads from any text, escapes and all (row 18).
- **`src/refraction.cyr`**: Bennett's and Saemundsson's formulas, the altitudes where they turn in full (A8).
- **The bits gate**: 36,814 rows, 428 of them `star`'s, 1,004 `refraction`'s and 171 `Star`'s JSON. **Tests**: 1.1.0's 11 and 18, and a star's memory, refused at every
  point of a read and a copy; the JSON fuzzer reads stars too. **Benches**: six twins; `find_star` takes 603 ns and `brightest_stars_10` 65 ns, where 1.1.0's record
  has 2.4 µs for each.

### M4 part 4, 2026-12-20

- **`src/apparent.cyr`**: where a body is seen, and its geometric place, each tagged with the corrections it has. A planet's place is on the equinox of now (A12), and
  its light-time is taken to 1e-9 day (A13).
- **The sky gate is open**: [`scripts/oracle/sky.py`](../../scripts/oracle/sky.py) asks the bundle for 11,318 apparent places and holds them to JPL's DE440, on one
  ecliptic, in 5 s. Its bounds are fixed from what the port gives now ([ADR 003](../adr/003-three-gates-truth-bits-sky.md)) and are never raised. Three faults planted
  in the bundle were caught: one pass of light-time, A12 undone, and a constant of aberration 0.05″ too large.
- **Against DE440 over 1950–2050 the port is nearer than 1.1.0 in rms** for eight bodies, the same for the Moon, and further for Uranus, 0.192″ rms from 0.185″: TOP2013's
  Uranus is 0.16″ ahead of DE440 there, and 1.1.0's equinox error hid a little of it. The table is in [`port-parity.md`](port-parity.md).
- **M4 is whole**: its surface, 34 of 34, and its 43 unit tests, and 1.1.0's 5 of `tests/accuracy.rs` against Horizons, with its own table in `tests/data/`. **The bits
  gate**: 35,208 rows, 510 of them `apparent`'s and 53 `PositionType`'s JSON. **Benches**: Mars 280 µs, the Sun 38.6 µs, the Moon 79.7 µs (1.1.0's record 64.1, 14.4
  and 42.8 µs).
- The generator makes its modules several at a time, 6 s where it would take 11.

### M4 part 3, 2026-12-20

- **`src/aberration.cyr`**: light-time and its correction, annual aberration, and the Sun's deflection of light. The aberration takes the eccentricity and perihelion
  of the date (A7), with the date as a fifth argument (row 17), and the speed of light is the exact one in au a day (A8). The vector from the Earth to a body, which
  1.1.0 writes out here and in `planetary`, is here for both.
- **The light-time callbacks** are ADR 007's, `fn cb(ctx, call: *JyotishPlaceCall): i64`. A code other than none that one returns comes straight back, as from the
  root finder's, so a planet's refusal is not lost; the ADR has it now. The record's type goes on the parameter: assigning an untyped word to a typed pointer inside
  the function draws a compiler warning.
- **The bits gate**: 34,643 rows, 997 of them `aberration`'s, none of `planetary`'s moved. **Tests**: 1.1.0's 6, and one group for the callbacks. **Benches**:
  `apply_aberration` 300 ns (1.1.0's record 192 ns) and `light_time_correction` 469 µs (134 µs), which is four places of Mars and one of the Earth.

### M4 part 2, 2026-12-20

- **`src/planetary.cyr`**: a planet's geocentric place, all eight at once, and the Keplerian orbits of the Meeus tier with JPL's mean elements, generated in
  `src/planetary_tables.cyr`. `jyotish_compute_all_positions` writes eight records to room its caller has, since there are always eight, and evaluates the Earth
  once, where 1.1.0 does it for each: the same bits, in 502 µs.
- **For A12**, which `apparent` will use: a planet's place at one date on the equinox of another, and in `nutation` the inverse of the ecliptic precession, which
  1.1.0 has not.
- **1.1.0's second event**: a Kepler solver that does not converge, at error, with its three fields. `_jyotish_event` takes a line of fields now, in place of the
  one f64 of before, and will serve the three events still to come. `logging.tcyr` has its text; the replay takes such events and prints nothing.
- **The bits gate**: 33,640 rows, 1,147 of them `planetary`'s and 108 the inverse precession's. **Tests**: 1.1.0's 12. **Benches**: Mars 107.7 µs and all eight
  501.9 µs (1.1.0's record 29.2 and 206.8 µs), and those of part 1 taken again.

### M4 part 1, 2026-12-20

- **`src/sun.cyr`**: the Sun's geometric longitude, latitude and distance from the Earth's by VSOP87D, on the frame every place is on; its position with a civil
  timestamp; the equation of time, with Meeus's eccentricity whole (A8); and his chapter 25. The Earth's place on that frame, which 1.1.0 has in `planetary`, is
  here, where the planets will find it.
- **`src/moon.cyr`**: ELP/MPP02's place under the Moon's own names, her position, and Meeus's chapter 47 from two generated tables, `src/moon_tables.cyr`, in his
  order, which is 1.1.0's.
- **The bits gate**: 32,385 rows, 630 of them `sun`'s and 420 `moon`'s. **Tests**: 1.1.0's 7 and 8. **Benches**: four twins, taken again in part 2 on a quieter host.
- **Found by the bits gate**: `1 | -1 =>` in a `match` is not two patterns but the value −1, so the terms with M once took E² for E, 1e-6° in the longitude. Nothing
  else in `src/` had it. No compiler or lint warning says so.

### M3 part 3, 2026-12-20

- **`src/elp2000.cyr`**: the Moon's geocentric longitude, latitude and distance by ELP/MPP02, each alone or all three from one table of e^{ikθ}, summed as 1.1.0
  sums them, four Kahan sums taking the terms in turn. By D6 the functions are `jyotish_elp2000_longitude` and so on.
- **Generated**: `src/elp2000_tables.cyr`, 1.1.0's 2,915 terms from the Paris Observatory's files, their amplitudes and arguments computed exactly and rounded once
  (A9), and each factor as its place in the table, which 1.1.0 works out at compile time. The distance's scale is the exact quotient too, one unit in the last
  place from 1.1.0's, which `gen.py` lists with its reason in `ROUNDED_ONCE`.
- **M3 is whole**: its surface, 11 of 11, and its 22 unit tests. **The bits gate**: 31,335 rows, 380 of them `elp2000`'s. **Tests**: 1.1.0's 6, with its generator's
  own sums, Table 8 of the theory's note, and DE441. **Bench**: 68.3 µs (1.1.0's record 29.7 µs), where P6's floor is 47.6 µs. It took 89 µs until the factors'
  places were walked by a pointer.

### M3 part 2, 2026-12-20

- **`src/top2013.cyr`**: Jupiter to Pluto: the six elliptic variables, and the heliocentric place on the ICRS, on the mean ecliptic of J2000.0 and on that of date.
  The sums are 1.1.0's, a Kahan sum for each of 78 slots and e^{ikθ} as a product of three table entries. The place on another date's equinox is in as a private
  function, which A12 needs in M4. The rotation to the J2000.0 ecliptic is computed at each call, where 1.1.0 keeps it: under 1 µs of 71.
- **Generated**: 29,282 terms from the IMCCE's TOP2013.dat, 1.1.0's to the bit, a file for each planet. `cyrius distlib` reads at most 1,024 KB of a module, and one
  file for the five came to 1.4 MB. The bundle is 2.0 MB now, and a program that reads TOP2013 659 KB on x86_64.
- **The bits gate**: 30,952 rows, 1,093 of them `top2013`'s. **Tests**: 1.1.0's 10, with the authors' own check values and DE441's vectors from Horizons.
  **Bench**: Saturn 71.4 µs (1.1.0's record 43.7 µs), 4 % over P6's floor.
- **The surface check** leaves the tables' rows out of what it searches: with them it took 7 s where it takes half a second, for the same report.

### M3 part 1, 2026-12-20

- **`src/vsop87.cyr`**: the Earth's heliocentric place, whole and by variable, and the other seven planets', each power's terms and then the powers summed with
  Kahan's compensation, as 1.1.0 sums them. A planet's place goes to an `f64[3]`. The Sun, the Moon and Pluto are refused with 1.1.0's message, and a number that is
  no body with the port's own (row 8), from `_jyotish_planet_check` in `planet`, which the modules to come share.
- **Generated**: `src/vsop87_tables.cyr`, 5,880 terms from the IMCCE's files as bit patterns (ADR 006): 1.1.0's 5,334 and the 546 of A10. Each body has a table of
  its own, so a program carries what it reads: 56 KB with the Earth's place alone, 217 KB with the other seven.
- **The bits gate**: 29,855 rows, 486 of them `vsop87`'s. **Tests**: 1.1.0's 6. **Benches**: the Earth 26.0 µs (1.1.0's record 12.0 µs) and Jupiter 62.7 µs
  (27.8 µs), both at the floor P6 measured, which is the correctly rounded cosines and the Kahan additions.
- **The gate** runs the benches with `-v` too, and `BIG_TABLES` names this module's test and bench. The whole run takes 108 s.

### M2 part 3, 2026-12-20

- **`src/frames.cyr`**: the matrices and vectors, the frame bias, the IAU 2006 precession matrix, the ICRS to the mean equator and ecliptic of date, FK5 and the
  ICRS both ways, and VSOP87 to FK5 and to IAU 2006. `Matrix3` is `JyotishMatrix3`, a record with one `f64[9]` field by rows, and a `[f64; 3]` an `f64[3]` passed
  by pointer; results go through an out-pointer, which may be one of the inputs. The two atan2 of `to_spherical` keep every digit, as 1.1.0's do.
- **`vsop87d_to_iau2006` goes to t⁵** (A6): the exact difference of the IAU 1976 and 2006 precessions, five generated constants where 1.1.0 has the first three.
- **M2's surface is whole: 59 of 59**, and so are its 68 unit tests. **The bits gate**: 29,369 rows, 3,051 of them `frames`'. **Tests**: 1.1.0's 5, against ERFA's
  bp06 and fk52h values and Meeus 32.a, and one group of the port's own, for results over their inputs. **Bench**: `icrs_to_mean_ecliptic_matrix`, 943 ns (1.1.0's
  record 212 ns). P6 put its floor at 621 ns: seven sin_cos and a sine. The matrix product is written out, each element read once; its loop cost twice as much.

### M2 part 2, 2026-12-20

- **`src/nutation.cyr`**: IAU 2000B (77 terms, with nut00b's offsets for the planetary terms it leaves out), IAU 2000A (678 luni-solar and 687 planetary terms)
  and 2006A, the true obliquities, the IAU 2006 precession, the frame bias, and Meeus's two forms. Its sums are Kahan's in ERFA's term order, as 1.1.0's are.
  The place on the ecliptic takes its latitude by atan2 (A16), and Meeus 21.3 its own arcseconds where 1.1.0 rounded them to degrees (A8, C2).
- **Generated**: `src/nutation_tables.cyr`, the three series from ERFA 2.0.1's nut00b.c and nut00a.c, with ERFA's notice as its terms ask. Every term is
  integers: the multipliers as `i8` and the amplitudes as `i32`, 41,818 bytes in all, which keeps every build but the replay under the compiler's 128 KB
  advisory. The Meeus coefficients join `src/constants.cyr`, and with them `TAU`. **`_jyotish_fmod`** in `mathx` is Rust's `%` of f64s, which 2000A reduces
  each argument with.
- **The bits gate**: 26,318 rows, 2,715 of them `nutation`'s and 1,029 Rust's `%`. **Tests**: 1.1.0's 18 of `nutation` and 7 of `iau2000a`, against Meeus 22.a,
  ERFA's own test values, the IERS 2010 tables to 1 µas, and 2000B within 1 mas of 2000A at the pole over 1995–2050. **Benches**: the three twins; 2000B takes
  9.0 µs (1.1.0's record 2.6 µs) and 2006A 186 µs (118 µs). 2000B takes each term's sine and cosine at once: both are correctly rounded, so the bits are the
  same and the time falls from 13.2 µs.
- **The gate allows ADR 006's advisory**: the replay, which will read every table, passes 128 KB of static data now, and the compiler says so once. `gates.sh`
  runs the suites with `-v`, so each build is named, and allows the advisory once in the builds `BIG_TABLES` names; anywhere else it is a warning like the rest.
  Its counts of bytes are the target's own, so the comparison of targets leaves it out.
- `literals.py --complete` names 11 literals of `nutation.rs` that the port has not: the `asin` clamp's two (A16) and Meeus 21.3's nine in degrees (C2).

### M2 part 1, 2026-12-20

- **`src/calendar.cyr`**: dates and JDNs both ways in both calendars, Unix time, dates with a time of day, Julian centuries and sidereal time. Its integer steps
  are exact in an i64 over 1.1.0's whole range, ±7.8e11 days. GMST takes the IAU 1982 definition's numbers in full (A8, C1). `jd_to_gregorian`'s six results are a
  record, `JyotishDateTime` (row 4), and a year past an i32 is refused (row 9).
- **`src/delta_t.cyr`**: the USNO's 681 observations, the prediction to 2150, and Espenak and Meeus before 1955 with their own correction for ELP/MPP02's lunar
  acceleration (A4), about 12 s in 1000. The two modules land together: each calls the other.
- **Generated**: the observations as a table of bit patterns, `src/delta_t_observed.cyr` (ADR 006), and in `src/constants.cyr` each landed module's constants from
  their sources, its guards as 1.1.0 has them, and the numbers of the formulas the port repairs. **The first event**: ΔT outside −500…2150, at debug, with its year.
- **The bits gate**: 22,557 rows, 3,867 of them `calendar`'s and 1,939 `delta_t`'s, 74 of those refusals with 1.1.0's text. **Tests**: 1.1.0's 27 of `calendar`
  and 11 of `delta_t`; the event in `logging.tcyr`. **Benches**: six twins, in [`benchmarks-rust-v-cyrius.md`](../benchmarks-rust-v-cyrius.md).
- **The gate needs the published sources** from now on: the generator reads the tables from them. It stops at once without them and names the fetch; CI keeps them
  in a cache, and a fetch that fails fails the job.
- Found by the gates and fixed: the comment rewrapping of parts 2 and 3 had folded the `# spec:` and `# own:` lines of three files into their paragraphs.

### M1 part 3, 2026-12-20

- **`src/logging.cyr`**, under `-D JYOTISH_LOGGING` with sakshi: `jyotish_log_init` reads `JYOTISH_LOG` and takes `warn` when it is unset or not understood, as
  1.1.0's `try_init` does, and `_jyotish_span` opens the span of an `#[instrument]` function, which a `defer` closes on every way out. The 223 golden rows of
  `JYOTISH_LOG` values come from a model of tracing-subscriber's filter. The port keeps one level for the library, so a module's level is refused with a warning
  (ADR 002 row 19), and a second call changes nothing (row 13). 1.1.0's 17 spans and 5 events join with their modules. **M1's surface is whole: 38 of 38.**
- **The gate and CI take minutes.** The truth gate in full, the presence check and probes P2 and P7 depend on the oracle's files alone, so
  `scripts/oracle/records.py` runs them once and records their verdicts with the sha256 of their inputs; the gate checks the records in seconds, as it already
  checked the mutants'. `CLAUDE.md` has the rule. CI's timeout is 20 minutes.
- The bundle builds and runs with the flag and without on three targets, and the suites pass again with the spans compiled in. Under wine an empty `JYOTISH_LOG`
  is off, as in 1.1.0; real Windows is not checked.

### M1 part 2, 2026-12-20

- **`src/error.cyr`**: the codes of D10, 1.1.0's five variants in order and then the port's own two, `OUT_OF_MEMORY` and `DESERIALIZE`; `JyotishError`'s Display
  text byte for byte; and the message builder every module's errors use, with the placeholders 1.1.0's 48 messages need: `{}`, `{:.N}`, an integer and a name.
- **`src/owned.cyr`** and **`src/numtext.cyr`**: falak's owned buffers and regions, and Rust's `{}` and `{:.N}` of an f64. A refused allocation is
  `JYOTISH_ERR_OUT_OF_MEMORY` with everything as it was (ADR 002 row 7).
- **`src/json.cyr`**: falak's parts of a codec, cut to what the landed types use; the rest joins with the first type that needs it. **`src/planet.cyr`**: `Planet`,
  its Display and JSON, and `PlanetaryPosition` with `new` and its JSON. A number that is no body is refused wherever a body goes (row 8).
- **The bits gate** now replays 16,737 rows: the numbers' texts, the errors' texts and placeholders, and JSON both ways, 1,270 rows of which 273 are refusals.
  The reader's rows come from a model of serde_json 1.0.157 and serde_derive 1.0.230 (`scripts/oracle/emit/jsonread.py`, falak's): an array for a struct, a field
  twice, unknown fields, a float for an i64, 1e400. No document that 1.x reads is refused.
- **Tests**: 1.1.0's 5 tests of `error` and 3 of `planet` ported; the foundation suite reads and writes with memory refused at every point. 6 suites, 212 checks.
  The JSON fuzzer reads 60,000 damaged documents under both poison modes: a refusal says why and changes nothing, and what is read writes back as itself.
- **Benches**: 1.1.0's three of a body, twinned: Display 45 ns (1.1.0 48), JSON written 81 ns (43) and read 268 ns (69). The read parses bayan's whole tree
  where serde_derive's visitor reads in one pass. Measured, never gated; [`benchmarks-rust-v-cyrius.md`](../benchmarks-rust-v-cyrius.md) has the load.
- **The manifest** takes four stdlib leaves with their first callers: bayan, float_text, freelist and fnptr; bayan brings chrono, hashseed and slice.

### M1 part 1, 2026-12-20

- **The bundle**: `dist/jyotish.cyr`, from `[lib]` in `cyrius.cyml`: the generated constants, `mathx`, `num` and `coords`. A consumer that includes it alone
  builds without a warning and runs on three targets; on ELF it is 16,928 bytes, since dead-code elimination keeps what it calls.
- **`src/mathx.cyr`**: the 26 float methods 1.1.0 calls. The nine transcendentals are ganita's correctly rounded functions; the rest are Rust's rules.
- **`src/num.cyr`**: Kahan's sum, and `_jyotish_find_root`, crate-private in 1.1.0 and used by every search from M6. Its function is a callback in ADR 007's shape,
  `cb(ctx, call)` with a `*JyotishRootCall`, and a code the callback returns comes straight back, as Rust's `f(c)?` does.
- **`src/coords.cyr`**: the six functions, with the declination by atan2 (A16).
- **`src/constants.cyr`** is generated: Rust's π and the two factors of `to_radians` and `to_degrees` for now. Each module's constants join with it.
- **The bits gate**: `tests/parity.tcyr` replays 9,881 golden rows (constants, the primitives, Rust's float rules, `coords`, and `find_root` over a smooth function,
  a step and one that refuses), every one bit-identical on x86_64 ELF, aarch64 and PE.
- **Tests**: 1.1.0's 9 tests of `num` and `coords` ported, with the special values Rust documents for each float method; 4 suites, 92 checks. Fuzzing: 200,000
  rounds, nothing broken. Coverage: every public function runs.
- **Cost**, on this host: sin 80 ns and atan2 92 ns a call through the bench's dispatch, whose floor is 8 ns; `ecliptic_to_equatorial` 757 ns; a Kahan addition
  9 ns. 1.1.0 has no bench of these.

### M0 part 5, 2026-12-20

- **Part 4's leftovers**: its rows are marked accepted, and the truth gate ran in full on the files as they are: 278 cases, 133,652 rows, none past K = 16, in
  30 minutes on 14 workers. `truth_mutants.py` ran in full and wrote its record: 636 literals made wrong, 461 caught, every survivor explained, after five stale
  reasons were taken out.
- **The gate run**, on a quiet host: 41 steps pass in 28 minutes, 28 of them the truth gate's (`--rows 200`, 8 workers). The two skips wait for M1: the bundle and
  coverage. The benches were run alone as well: `cyrius bench` has only the scaffold's, and P6's figures are within 3 % of part 4's.
- **The gates**: [`scripts/gates.sh`](../../scripts/gates.sh) runs every check, and CI runs the same script. CI keeps the published sources in a cache, since the
  models read them; without them the gate names what it skips. The workflow has not run on GitHub yet.
- **Surface parity**: 373 items of 1.1.0's public surface, each with its Cyrius name or an [ADR 002](../adr/002-port-api-divergences.md) row. Nine names clash in one
  namespace, so eight modules keep theirs in front, by D6; ADR 002 has the rule.
- **The ledgers**: [`rust-test-ledger.md`](rust-test-ledger.md) has the 404 tests, 114 documentation examples and 49 benches, 18 of them held with the falak bridge. The upstream
  ledger reads the plan's §8.
- **Found by the new checks**: eight undocumented functions in P1's probe, now documented.

### M0 part 4, 2026-12-20

- **P4**: every function in binary64 and at 256 bits; 278 cases, none past K = 16. Five groups of conflicts, A12–A16.
- **P5**: 1.x's JSON for 16 types, 0 differences on three targets. **P6**: the cost of the 49 benches.
- The port's tables come from the published files alone (`theories.py`): VSOP87D has 5,880 terms, 546 more than 1.1.0 (A10).
- No Cyrius file changed, so the suites were not run again.

### M0 part 3, 2026-12-20

- **The sources**: 76 files at pinned hashes, 73 MB, from the IMCCE, the Paris Observatory, the USNO, JPL, NASA, ESA, NumFOCUS and others. CDS was down; ESA's
  archive served Hipparcos, and the Internet Archive the JPL table that still had Pluto.
- **P3**: 38,896 series terms and 1,087 numbers against their sources. Every term is right.
- **P7**: every documented rms holds. Six maxima, the stations, chapter 47's Moon at its worst and the lunar γ do not.
- **New conflicts**, each a row of [ADR 002](../adr/002-port-api-divergences.md): Diphda's right ascension is 3.8° wrong and six other stars are off (A3); the Sun's
  rise and set, 5 s (A5); a precession cut at t³ (A6); VSOP87D's truncation, 0.16″ where 0.1″ is documented (A10).
- **Planted faults**: 11 in the tables and records and 466 changed digits in the constants, all caught.
- No Cyrius file changed, so the suites were not run again.
- The details are in [`port-parity.md`](port-parity.md).

### M0 part 2, 2026-12-20

- **The reference core** is in [`scripts/oracle/`](../../scripts/oracle/README.md): falak 2.0.1's tools, re-pointed. MPFR's binding is checked
  against series of its own in fixed point.
- **The spec is recorded**: 511 facts, which give the plan's counts again: 178 public functions, 18 structs, 13 enums, 404 tests, 114
  documentation examples, 49 benches, 17 spans, 5 events, 16 serde types and 38,896 terms. A table of more than 64 rows is recorded by the
  sha256 of its values.
- **P1**: 72 checks of the language forms, and every table and 1,170 TOP2013 sums to the bit, on three targets.
- **P2**: 2,268,736 arguments a target against MPFR, 0 mismatches.
- **The golden corpus** has its first two modules, `math` and `text`: 8,133 rows.
- **Planted faults**: 13, all caught: 11 in the reference tools, and the self-tests of P1's tables and of P2.
- The details are in [`port-parity.md`](port-parity.md).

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
- **Reference tooling**: Python 3 and MPFR 4.2.2 through ctypes; gcc 16.2.1 for ERFA 2.0.1 and the series sums. No Rust.

## Source

- **Rust spec**: `rust-old/`, 5,219 lines of library code and 40,670 of tables. Frozen.
- **Cyrius port**: 49 files in `[lib]`: 8,444 lines by hand, and 28,962 generated (the constants, ΔT's observations, the nutation series,
  VSOP87D, TOP2013, ELP/MPP02, Meeus's Moon, JPL's mean elements and the stars). `src/main.cyr` is the scaffold's. The bridge, `[lib.orbital]`, is one file of
  185 lines.

## Tests

41 suites, 1,241 checks, on x86_64 ELF, ELF with `--bounds`, aarch64 and PE, and again with the spans compiled in; three fuzzers. Of 1.1.0's 404 tests, 403 are ported
and one is not carried (ADR 002 row 14); all 114 of its documentation examples are ported, and all 49 of its benches have their twins. The golden replay is 50,461 rows
and the bridge's 806, bit for bit; the sky gate 11,318 apparent places and 7,360 two-body ones.

## Dependencies

stdlib only: string, fmt, alloc, vec, str, syscalls, io, math, ganita, bayan, float_text, freelist, fnptr and sakshi (bayan brings chrono, hashseed and
slice); for tests, assert and bench. The bridge alone, `orbital`, stands on falak 2.1.1, an optional dependency (ADR 008).

## Consumers

kiran 1.0.0 (Rust) stays on crates.io 1.x. hoosh and agnosai do not list jyotish today. The port, its audit and the repairs are done, and the one
bridge with them; consumer work comes after 2.1.0. The zugot recipe still names 1.0.0, and the agnosticos page still says Rust.

## Next

**The tag `2.1.0`**, the maintainer's, on the commit of the version cut; the workflow then releases it, both bundles with their sidecars. The zugot recipe, which
another agent repairs, and the agnosticos page follow; then the consumers.
Each part ends with the full gate run, a summary and a request to commit.

**Worth knowing**

- `bash scripts/gates.sh` takes minutes. Run it alone: it times the benches, and it uses wine and qemu.
- After a change to a model, a truth or the published record, the gate fails until the long runs are done again: `truth_mutants.py .` (30 minutes on 14
  workers) and `records.py --write truth .` (40 minutes), and `--write accuracy` or `--write primitives` for what they read. Run one at a time. They print only
  when they end: an empty log is not a hang.
- **A `test-win` that fails for a suite with "exit 0, but no assert summary" is Wine losing output**, not the port: `logging.tcyr` did it once at M8 part 1, on a busy
  host, and then passed nine times. Run it again.
- `literals.py --complete` is the gate's. A literal of 1.1.0 that a repair drops needs a line in its `DROPPED`, with ADR 002's row.
- A build that reads more than 128 KB of tables prints `large static data`. Only the builds in `gates.sh`'s `BIG_TABLES` may; add one there by name when its
  tables need it, never by loosening the count.
- `cyrius distlib` refuses a module past 1,024 KB. A larger table goes in more than one file.
- **The bridge's bundle does not compile alone**: `cyrius distlib --all` writes it and exits 1, and `--check` passes. Never pipe `distlib` into a reader that stops
  early: killed, it leaves `dist/.check-*` and `dist/.dlverify-*` behind.
- In a `match`, `1 | 2 =>` is the one value 3, not two patterns, and nothing warns. Give each value an arm of its own, or use `if`.
- The gate needs the published files in `scripts/oracle/downloads/` (`published.py --fetch .`); without them it stops at once. CI keeps them in a cache.
- `build/oracle/` holds scratch from part 4. It is ignored by git and nothing reads it.

**Open questions for the maintainer**

- Filing L1 with cyrius (its limit of 16,384 distinct float literals).
