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
| 3 | `From<std::io::Error>`, and the operating system's text in an I/O message | the `IO` code, with a message of the port's own that has the system's number for the error | code |
| 4 | `[f64; 3]`, `Matrix3`, `[f64; 12]`, and tuples of more than three values | records passed by pointer, results through an out-pointer (D13). A slice of `(AspectKind, f64)` pairs is an array of `JyotishAspectOrb` and its length | element-wise |
| 5 | `light_time_correction<F, G>` | two callbacks, `cb(ctx, call)` ([ADR 007](007-light-time-callbacks.md)) | golden rows |
| 6 | `Option<T>` results and fields | a presence flag plus the value | class A |
| 7 | `Vec` and `String` results | owned arrays and byte strings with `_init` and `_drop`; an allocation failure returns `JYOTISH_ERR_OUT_OF_MEMORY` where Rust aborts. `seasons_of_year` and `next_four_phases`, whose `Vec`s always hold four, fill an array of the caller's | element-wise |
| 8 | enums, `#[non_exhaustive]` or not | integer `JYOTISH_*` members, append-only, with the `_ =>` arm. A number that is no member is refused; the methods of `Sign`, `AspectKind`, `Season` and `LunarPhase`, `find_aspect_with_orbs`, `naif_id` and `SpkFile::planet_id`, which give no code, answer −1 or a NaN | class A |
| 9 | `i32` years, `u32` months, days and hours | a value past the Rust type's range is `JYOTISH_ERR_INVALID_PARAMETER` | tests |
| 10 | glibc's functions | correctly rounded ([ADR 004](004-correct-rounding-and-rust-float-semantics.md)) | class F, listed |
| 11 | the `meeus` and `jpl` features | always in the bundle; dead-code elimination drops what is not called (D7) | — |
| 12 | the `orbital` feature: `solve_kepler`, `heliocentric_state`, `compute_position`, `orbital_period_days`, `orbital_velocity_km_s` and `HeliocentricState`; falak's `OrbitalElements` exported again as `FalakOrbitalElements` | held by 2.0 (D9). Since 2.1.0 a bundle of its own on falak 2.1.1, `dist/jyotish-orbital.cyr`, the module's name in front of each (D6): `jyotish_orbital_solve_kepler` and so on, and `JyotishHeliocentricState`. falak's own `FalakOrbitalElements` is in the program with falak's bundle. The period and the speed answer a NaN where falak has none; A25 and A26 change their values ([ADR 008](008-orbital-bridge-on-falak.md)) | golden rows, class A for a refusal; tests |
| 13 | the `logging` feature and tracing's line format; `logging::try_init`, which returns an error when a subscriber is set already | `-D JYOTISH_LOGGING`, and sakshi's line format (D8); `jyotish_log_init`, which returns the level in force, and on a later call changes nothing and returns it again | each span's and event's level and name; tests |
| 14 | `SpkFile` is `Send` and `Sync`, behind a `Mutex` | an open kernel belongs to one thread (D15), so 1.1.0's test that the type has both is not carried | — |
| 15 | `Debug` text on every type | not carried: JSON is the text form | — |
| 16 | a float read from JSON can be off in the last place, because serde_json was built without `float_roundtrip` (measured by tara, its ADR 002 row 15) | correctly rounded, so every value written reads back to the bit | class A |
| 17 | `annual_aberration(sun_lon, obj_lon, obj_lat, obliquity)` and `apply_aberration(…)` | a fifth argument, `jd_tt`: row A7's terms need the date, and 1.1.0's signature has none. Found by P4 | golden rows |
| 18 | `Star` is read from JSON only out of text that lives as long as the program, with no escape in its two names (`&'static str`) | from any text; the names are copied. Found by P5 | class A |
| 19 | `JYOTISH_LOG` is a tracing-subscriber filter: levels by module, library, span and field, and `warn` when it is unset or does not parse | one level for the whole library, as sakshi has. An item is a level or `jyotish=<level>`. A `JYOTISH_LOG` that names anything else, such as one module's level, is refused with a warning, and `warn` holds | golden rows, class A |
| 20 | `next_ingress` never returns at a JD so large that a step of its search leaves it as it is: 2.3e15 for the Moon, 9e15 for the Sun | `JYOTISH_ERR_INVALID_PARAMETER`. Every search but the eclipses' refuses a JD over some 8.8e12, of which an f64 does not tell the minutes, where some of 1.1.0's give the JD itself for the event. Found at M6, and by the audit of 2.0.0 | tests |
| 21 | `SpkFile::open` takes any `AsRef<Path>`; a kernel's text stands in a message as `{:?}` writes it, which escapes every character that does not print | the path is a C string, and a null one is `JYOTISH_ERR_INVALID_PARAMETER`; only ASCII's control characters, the quote and the backslash are escaped. NAIF's names are ASCII | golden rows, class A |
| 22 | a function that returns a `Result` can return `Ok` with a NaN or an infinity: a place at a NaN date for Mercury to Mars, Pluto's past the year 16,000, a kernel's record with a NaN in it; and `tropical_sign(NaN)` is Aries, at a NaN | **a success holds finite numbers.** A date that is not finite is `JYOTISH_ERR_INVALID_PARAMETER`; one past what TOP2013 has an orbit for, and a kernel without a state there, `JYOTISH_ERR_EPHEMERIS`; and what passes an f64's range `JYOTISH_ERR_MATH`. So can `sun_position`, `moon_position`, `apparent_sun`, `apparent_moon`, `topocentric_moon`, `correct_lunar_position`, `tropical_sign` and `sidereal_sign` refuse, which 1.1.0's cannot. Found by the audit of 2.0.0 | golden rows, tests |
| 23 | serde_json passes over a field it does not know however deep it nests, and with half a surrogate pair in its text | nesting past 128 levels, and half a pair, are `JYOTISH_ERR_DESERIALIZE` there too. Found by the audit of 2.0.0 | class A |

**Names** (D6). `scripts/surface_parity.py --list` gives the Cyrius name of every item, and the gate asks for it when the item's module lands. A function is
`jyotish_<name>`. Nine of 1.1.0's names stand in two modules each, so these modules keep theirs in front:

| Module | Example |
|---|---|
| `vsop87`, `top2013`, `event`, `phenomena`, `physical` | `event::next_conjunction` is `jyotish_event_next_conjunction` |
| `moon`, `elp2000`, `sun`, where it stands for `lunar_` or `solar_` | `moon::lunar_longitude` is `jyotish_moon_longitude` |

The kernel reader's constants are `JYOTISH_NAIF_*`, `Matrix3` is `JyotishMatrix3`, and `logging::try_init` is `jyotish_log_init`.

### Accuracy

Values the port repairs (D4). The candidates are S1, S2 and F1–F8 in the [port plan](../development/jyotish-port-plan.md) §3.2. **A row
is added here when probe P3, P4 or P7 confirms its candidate**, with 1.1.0's value or formula, the accurate one and the measured
difference. The measurements are in [`port-parity.md`](../development/port-parity.md).

**Every row is accepted.** A1 and A2 are D4's. P3 and P7 proposed A3 to A11, and the maintainer accepted them on 2026-12-20 ("Accept all, go on"). P4 and P5 proposed
A12 to A16, a planet's own parallax in A5, A10's count and API rows 17 and 18, and the maintainer accepted them the same day ("accept"). **Rows 22, 23, A17 and A18 came
of the audit of 2.0.0** ([2026-12-21](../audit/2026-12-21-audit.md)), and the maintainer accepted them the same day; so A19 to A24, and row 20 widened to every search,
which its repairs of the searches and the houses brought ("Accept the rows"). **A25 and A26 are 2.1.0's bridge's**, accepted with
[ADR 008](008-orbital-bridge-on-falak.md) ("Accept, start part 1").

| # | Where | 1.1.0 | 2.0.0 | What it moves |
|---|---|---|---|---|
| A1 | `next_station`, `next_retrograde_station` (S1) | the zero of the motion between a day before and a day after | the zero of the rate | Mercury's stations by up to 17.4 min, Venus's 3.8, Mars's 2.7 |
| A2 | `rise_set_transit`, the Moon (S2) | three daily places interpolated, and the mean altitude 0.125° | the place at the moment, and the altitude from its parallax (Meeus ch. 15) | up to 30 s at 60° N |
| A3 | `NAVIGATIONAL_STARS` | Diphda 3.8° from its place; six other stars off by up to 5″ or by tens of mas a year | positions and motions from the new Hipparcos reduction; names, Bayer letters and magnitudes as they are | Diphda, and the last decimals of the others |
| A4 | `delta_t` before 1955 (F8) | Espenak and Meeus's polynomials as they stand | with their own correction for a lunar acceleration of −25.858″/cy², which is ELP/MPP02's | −2 s in 1600, −12 s in 1000, −49 s at year 0 |
| A5 | `rise_set_transit`, the Sun and the planets (S3) | geometric places, mean sidereal time | apparent places, apparent sidereal time, the Sun's parallax, and a planet's own by the same formula | the Sun by up to 5.3 s at 60° N, to 0.1 s; Venus at her nearest by 4 s more |
| A6 | `vsop87d_to_iau2006` (C4) | a cubic | the two terms more that the IAU 2006 precession has | 0.015″ at 5 centuries from J2000.0, 0.24″ at 10 |
| A7 | `annual_aberration` (F5) | the Earth's e and perihelion of J2000.0 | Meeus's terms in T | 0.003″ now, 0.05″ in 1500 |
| A8 | `gmst_degrees`, `precession_equatorial_meeus`, `Observer`, the refraction's limits, the standard altitudes, `equation_of_time`, `light_time`, `apparent_diameter` (C1–C3, C5–C7, F6, F4) | rounded or cut numbers | their sources', in full | at most 0.02″ or 0.09 s at 5 centuries; the Sun's diameter by 0.005″ |
| A9 | ELP/MPP02's amplitudes and arguments | computed in binary64 | computed exactly, rounded once | 2 ulp |
| A10 | VSOP87D's tables | 5,334 terms, up to 0.157″ from the full theory where 0.1″ is documented | 546 terms more (P4's count, on 100,000 dates; P3's 477 came of fewer), which hold 0.1″ on every date tried; 1.1.0's are among them | at most 0.06″ |
| A11 | documentation | the maxima of six bodies, ≈6″ for chapter 47's Moon, γ ~0.001 for lunar eclipses | what P7 measured: in particular 17″, and 0.003 rms | the text alone |
| A12 | a planet's apparent place, and every search on it | the place at `jd − τ` stays on the equinox of `jd − τ` | carried to the equinox of `jd` | from 0.001″ for Mercury to 0.030″ for Pluto; Neptune's mean offset from DE440 falls from 0.028″ to 0.004″ |
| A13 | the same | the light-time loop ends when τ changes by under 1e-6 day, and returns the place for the τ before | 1e-9 day | up to 0.004″ for Mercury |
| A14 | `compute_houses`, Placidus | a fixed-point iteration to 1e-12 rad, in up to 70 passes | Newton's method on the same equation, to the last digit | 4e-7″ |
| A15 | `next_greatest_elongation` | golden-section search on the elongation, which is flat at its top | the zero of its rate | up to 3.4 s for Venus and 1.9 s for Mercury, where about 0.1 s is documented |
| A16 | `elongation`, `elongation_from_sun`, `phase_angle`, `ecliptic_to_equatorial`, `precess_ecliptic_from_j2000`, `topocentric_moon` (F1, F2, F3, F7) | `acos` beside 0° and 180°, `asin` beside ±90°, `tan β` at the ecliptic's poles | `atan2` of the same vectors | 4e-3″ at most, and only there |
| A17 | `correct_lunar_position` | the mean equinox and mean sidereal time, with the true obliquity | all three true, and the nutation taken off the result | up to 0.12″ |
| A18 | `angular_separation`, and the aspects by it | `lon1 − lon2` turned into the circle first, so a small arc one way round has the last digits of 360° | the difference's size, the same either way round | 3e-14°, the last digits |
| A19 | every search but the eclipses' | it begins at `jd` itself, and an event is good to 1e-8 day, or 1e-6: asked again from the date it gave, it gives the same event about half the time, and `next_ingress` of the Sun gives it for ever | it begins twice that further on, and four times what an f64 of that size resolves | which event is given; one within 2 ms of `jd`, or 0.2 s, counts as `jd`'s own |
| A20 | `next_conjunction` and `next_opposition` of two bodies | a window of 1.15 synodic periods by the motions about the Sun, and of 800 days at least | 1.3 by the motions seen from the Earth, and 800 days at least | Venus or Mercury with Mars, and Mars with Jupiter, are refused at some dates: the longest wait in 12,000 years is 958, 815 and 985 days |
| A21 | the same, and `next_ingress` | one sign at both ends of a step is no event | where the curve turns back beside its target, the turn itself is looked at | some 19 pairs of events in 200 years for the planets by one another, and 14 in 800 years at the signs' edges |
| A22 | `ascendant`, and the houses by it | `atan2`'s own branch, which past the polar circles is the point that sets for a part of the day | the one of the two that is within 180° on from the Midheaven | 180°, for 17 % of the day at 69.65° |
| A23 | `rise_set_transit` | the day is looked through every ten minutes | and where the altitude turns by the horizon, at the turn | rises and sets of stays under ten minutes, on the days about a polar day or night |
| A24 | the eclipses' searches | the lunation of `jd` by the mean month; and any date | by the whole of Meeus's (49.1); and past his E's zero, after the year 25,501 and before −55,502, `JYOTISH_ERR_EPHEMERIS`, from `eclipses_in_year` too | 1.1.0 skips up to six months of eclipses 45,000 years off and more, and gives none for the year 100,000, with success |
| A25 | `orbital`'s functions but `solve_kepler` (ADR 008) | μ☉ = 1.32712440018e20 m³/s², DE405's | falak's, DE440's 1.3271244004127946e20 | speeds by 8.8e-11 of themselves, places not at all. `orbital_velocity_km_s` is a NaN where falak has no speed, where 1.1.0 gives an infinity at a radius of 0 or a semi-major axis of −0, and the speed of escape for an infinite one |
| A26 | `orbital_period_days` (ADR 008) | 365.256363 · a^1.5: the Earth's sidereal year, which holds the Earth's own mass | 2π √(a³/μ☉), Kepler's third law for a body of the Sun, by `falak_orbital_period`; a NaN where falak has no period: an a that is not positive or not finite, or from about 3.8e91 au | every period by 1.47e-6: 46 s at 1 au, 87 s for Mars, 3.2 h at 39.48 au. 1.1.0 gives 0 at 0, and an infinity or a number for the rest |

## Consequences

- **Positive** — a consumer reads one table to migrate.
- **Negative** — the register has to be kept current in every part; the surface gate enforces the API half of it.

## Alternatives considered

- **Record differences in the CHANGELOG only.** Rejected: a gate cannot read prose.
