# Migrating from jyotish 1.x (Rust) to 2.0.0 (Cyrius)

jyotish 2.0.0 is the Cyrius port of the Rust crate 1.1.0. It has all of 1.1.0 but the `orbital` feature, which returns in 2.1.0 as a bridge to
falak ([below](#the-orbital-bridge-rows-12-a25-a26)). [ADR 002](../adr/002-port-api-divergences.md) lists every deliberate difference, row by
row, and the rows are cited below. The Rust crate stays on crates.io at 1.1.0 and gets no further releases.

## Getting the library

Name the bundle in your `cyrius.cyml`. `cyrius deps` vendors it into `lib/` with the stdlib modules it needs, and `cyrius build` puts it
before your program, so no `include` is needed. It needs Cyrius 6.7.24 or later. `dce = true` leaves out of your program what it never calls,
the series tables above all.

```toml
[build]
dce = true

[deps]
stdlib = ["alloc", "fmt", "string", "syscalls"]

[deps.jyotish]
git = "https://github.com/MacCracken/jyotish.git"
tag = "2.1.0"
modules = ["dist/jyotish.cyr"]
```

```cyrius
fn main() {
    alloc_init();
    var sun: JyotishTypedPosition;
    if (jyotish_apparent_sun(&sun, 2461120.0) != JYOTISH_ERR_NONE) { return 1; }
    var p: JyotishPlanetaryPosition = sun.position;
    fmt_float(p.longitude_deg, 2);              # 359.88
    println(" degrees");
    return 0;
}
```

A program that reads the series of a planet or the Moon prints the compiler's advisory `large static data` when it is built. That is the
tables, and nothing is wrong.

| Cargo feature of 1.1.0 | In 2.0.0 |
|---|---|
| `meeus`, `jpl` | part of the one bundle (row 11) |
| `logging` | build with `-D JYOTISH_LOGGING`, and add `sakshi` to your own stdlib list (row 13) |
| `orbital` | a bundle of its own on falak since 2.1.0, `dist/jyotish-orbital.cyr` ([below](#the-orbital-bridge-rows-12-a25-a26), row 12) |

The [examples](../examples/) are the two programs of 1.1.0's documentation.

## Names

| Rust | Cyrius |
|---|---|
| a module's function, `calendar::gregorian_to_jd(…)`, `riseset::rise_set_transit(…)` | `jyotish_gregorian_to_jd(…)`, `jyotish_rise_set_transit(…)` |
| one of `vsop87`, `top2013`, `event`, `phenomena` or `physical` | the module's name stays: `jyotish_vsop87_earth_heliocentric`, `jyotish_event_next_conjunction` |
| one of `sun`, `moon` or `elp2000` | the module's name stands for `solar_` or `lunar_`: `moon::lunar_longitude` is `jyotish_moon_longitude` |
| a type, `HouseCusps`; `Matrix3` | `JyotishHouseCusps`, the same fields in the same order; `JyotishMatrix3` |
| a method, `star.position_at(jd)` | `jyotish_star_position_at(&star, jd)` |
| `Type::new(…)` | `jyotish_<type>_new(&out, …)` |
| an enum's variant, `Planet::Mars` | `JYOTISH_PLANET_MARS` |
| a constant, `calendar::J2000_0`, `jpl::EARTH` | `JYOTISH_J2000_0`, `JYOTISH_NAIF_EARTH` |

`python3 -I -B scripts/surface_parity.py --list` prints the name of every item. Names starting with `_jyotish_` are private to the library.

## Results and errors (rows 2, 3, 9)

A fallible function returns a code, `JYOTISH_ERR_NONE` when it succeeded, and puts its result at its first argument, or its second if the
first is what the function belongs to. When it fails, that is as it was. It takes an `err: *JyotishError`, which may be 0, for the message:

```cyrius
var jd: f64[1];
var why: JyotishError;
var text: JyotishBuf;
jyotish_error_init(&why, 0);
jyotish_buf_init(&text, 0);
if (jyotish_gregorian_to_jd(&jd, 2026, 2, 30, 0, 0, 0.0, &why) != JYOTISH_ERR_NONE) {
    # The text is 1.1.0's: "invalid parameter: day 30 not valid for month 2 (max 28)".
    if (jyotish_error_display(&why, &text) != JYOTISH_ERR_NONE) { return 1; }
}
if (why.code != JYOTISH_ERR_INVALID_PARAMETER || text.len != 56) { return 1; }
jyotish_buf_drop(&text);
jyotish_error_drop(&why);
```

`JyotishError`'s five variants are `JYOTISH_ERR_INVALID_PARAMETER`, `JYOTISH_ERR_MATH`, `JYOTISH_ERR_DATE`, `JYOTISH_ERR_EPHEMERIS` and
`JYOTISH_ERR_IO`. 2.0.0 adds `JYOTISH_ERR_OUT_OF_MEMORY` and `JYOTISH_ERR_DESERIALIZE`. No library function aborts: where Rust's allocator
would end the process, a function returns `JYOTISH_ERR_OUT_OF_MEMORY`. A year past an `i32`, or a month, day or hour past a `u32`, is
`JYOTISH_ERR_INVALID_PARAMETER`.

**A success is finite numbers** (row 22, since 2.0.1). Where 1.1.0 returned `Ok` with a NaN or an infinity, a date that is not finite is
`JYOTISH_ERR_INVALID_PARAMETER`, one past what the theories can follow `JYOTISH_ERR_EPHEMERIS` or `JYOTISH_ERR_MATH`.

## Arguments and results (rows 1, 4, 6)

- **A struct** goes in by pointer, and one that comes out fills your record: `compute_houses(system, lst, lat, eps)?` becomes
  `jyotish_compute_houses(&houses, system, lst, lat, eps, err)`.
- **Two or three values** come back as several values, `var lon, lat, r = jyotish_vsop87_earth_heliocentric(jd);`, or, from a function that
  can fail, as f64s one after another: `var v: f64[3]; jyotish_vsop87_planet_heliocentric(&v, planet, jd, err);`
- **One f64 from a function that can fail** is the same with one: `var jd: f64[1];`
- **An `Option`** is a flag and a value: `day.has_rise` and `day.rise`. `find_aspect` returns 1 and fills your record, or 0.
- **`seasons_of_year` and `next_four_phases`** fill an array of four that is yours. The seasons come as their four dates, in the order of
  `JyotishSeason`'s members.

```cyrius
var day: JyotishRiseSetTransit;
var code = jyotish_rise_set_transit(&day, JYOTISH_PLANET_SUN, 2026, 6, 21, 51.5, -0.1, 0);
if (code != JYOTISH_ERR_NONE) { return 1; }
if (day.has_rise == 1) {
    var up: JyotishDateTime;
    jyotish_jd_to_gregorian(&up, day.rise);     # 3:43 UT
    print_num(up.hour);
    print(":", 1);
    print_num(up.minute);
    println("");
}
```

## Two functions that ask for more (rows 5, 17)

- **`annual_aberration` and `apply_aberration`** take the date as a last argument, for the Earth's orbit of that date (A7).
- **`light_time_correction`** took two closures. It takes two functions, each with a context of yours. Each finds a date in a `JyotishPlaceCall`
  and puts the place there:

```cyrius
# A planet's place about the Sun at the date that is asked for. The planet's number is the context.
fn planet_at(planet: *i64, call: *JyotishPlaceCall): i64 {
    var v: f64[3];
    var code = jyotish_vsop87_planet_heliocentric(&v, load64(planet), call.jd, 0);
    if (code != JYOTISH_ERR_NONE) { return code; }
    call.lon_deg = v[0];
    call.lat_deg = v[1];
    call.radius_au = v[2];
    return JYOTISH_ERR_NONE;
}

# The Earth's, which needs no context.
fn earth_at(ctx, call: *JyotishPlaceCall): i64 {
    var lon, lat, r = jyotish_vsop87_earth_heliocentric(call.jd);
    call.lon_deg = lon;
    call.lat_deg = lat;
    call.radius_au = r;
    return JYOTISH_ERR_NONE;
}

var mars = JYOTISH_PLANET_MARS;
var seen: f64[4];                               # longitude, latitude, distance, and the light's days on the way
if (jyotish_light_time_correction(&seen, 2461120.0, &planet_at, &mars, &earth_at, 0, 0) != JYOTISH_ERR_NONE) { return 1; }
```

## Enums (row 8)

An enum is an integer with a fixed `JYOTISH_*` value, and new ones are only ever added at the end: match with a `_ =>` arm. An integer can hold
a number that is no variant. A function that returns a code refuses one, and the few that return a number answer −1 or a NaN.

## Vectors, strings and what owns memory (rows 7, 18)

A `Vec` or a `String` is a `JyotishBuf`, whose `ptr` and `len` you may read. These records own memory: `JyotishError`, `JyotishStar`,
`JyotishSpkSegment`, `JyotishSpkFile`, and any `JyotishBuf` a function fills. Make one with its `_init`, and free it with its `_drop`. When a function
fails, such a record is as it was. When it succeeds, there are three sorts:

- **A list replaces** what the buffer held: `jyotish_eclipses_in_year`, `jyotish_brightest_stars` and `jyotish_find_all_aspects`. So do
  `jyotish_star_from_json` and `jyotish_spk_file_open` with what their record held.
- **A text is added** to what the buffer holds: every `_to_json` and `_display`. Set `len` to 0 to start again, after a list too.
- **`_clone` and `jyotish_navigational_star` want a new record**, or one that has been dropped. They do not free what it holds.

```cyrius
var year: JyotishBuf;
jyotish_buf_init(&year, 0);
if (jyotish_eclipses_in_year(&year, 2026, 0) != JYOTISH_ERR_NONE) { return 1; }
var first: f64 = load64(year.ptr + offsetof(JyotishEclipse, jd_max));      # the k-th is k * sizeof(JyotishEclipse) on
jyotish_buf_drop(&year);
if (first < 2461041.5) { return 1; }
```

**A star** in the catalogue is a number. `find_star("Sirius")` gives a flag and that number, `brightest_stars(n)` the numbers in order, and
`jyotish_navigational_star(&star, number)` the star, whose two names are the library's own and need no `_drop`.

## JPL kernels (rows 14, 21)

`SpkFile` is a record that holds an open file, so it has to be dropped. It belongs to one thread: 1.1.0 had it behind a lock, and 2.0.0 has none.
Open one for each thread. The [example](../examples/jpl_kernel.cyr) is 1.1.0's.

## JSON (rows 15, 16, 23)

Every type that 1.1.0 wrote as JSON has `_to_json` and `_from_json`. They write 1.1.0's bytes and read its documents. Three things differ:

- A float reads back to the bit. 1.1.0 read some of its own floats one unit in the last place off.
- A document nested past 128 levels, or with half a surrogate pair in a string, is refused even in a field jyotish does not have.
- `Debug` text is gone. JSON is the text form.

```cyrius
var pos: JyotishPlanetaryPosition;
var text: JyotishBuf;
jyotish_buf_init(&text, 0);
if (jyotish_compute_position(&pos, JYOTISH_PLANET_MARS, JYOTISH_J2000_0, 0) != JYOTISH_ERR_NONE) { return 1; }
if (jyotish_planetary_position_to_json(&pos, &text) != JYOTISH_ERR_NONE) { return 1; }
if (jyotish_planetary_position_from_json(&pos, text.ptr, text.len, 0) != JYOTISH_ERR_NONE) { return 1; }
jyotish_buf_drop(&text);
```

## Logging (rows 13, 19)

`logging::try_init` is `jyotish_log_init`, which returns the level in force. A second call changes nothing. It reads `JYOTISH_LOG` as before: a level
(`debug`), or `jyotish=debug`. A directive for one module is refused with a warning, and the level is then `warn`. The spans and events are
1.1.0's, by the same names and at the same levels, and go through the stdlib's sakshi.

## The orbital bridge (rows 12, A25, A26)

Since 2.1.0, 1.1.0's `orbital` feature is a bundle of its own, `dist/jyotish-orbital.cyr`, on falak 2.1.1
([ADR 008](../adr/008-orbital-bridge-on-falak.md)). The core is as it was and needs nothing of falak. List falak first, and the bridge after
jyotish's core:

```toml
[deps.falak]
git = "https://github.com/MacCracken/falak.git"
tag = "2.1.1"
modules = ["dist/falak.cyr"]

[deps.jyotish]
git = "https://github.com/MacCracken/jyotish.git"
tag = "2.1.0"
modules = ["dist/jyotish.cyr", "dist/jyotish-orbital.cyr"]
```

```cyrius
var mars: JyotishHeliocentricState;
if (jyotish_orbital_heliocentric_state(&mars, JYOTISH_PLANET_MARS, 2461120.0, 0) != JYOTISH_ERR_NONE) { return 1; }
fmt_float(mars.position[0], 3);              # 1.224
println(" au from the Sun along x");
var year: f64 = jyotish_orbital_period_days(1.0);
fmt_float(year, 4);                          # 365.2569
println(" days");
```

| 1.1.0 | 2.1.0 |
|---|---|
| `orbital::solve_kepler(m, e)` | `jyotish_orbital_solve_kepler(&nu, m, e, err)` |
| `orbital::heliocentric_state(planet, jd)` | `jyotish_orbital_heliocentric_state(&state, planet, jd, err)` |
| `orbital::compute_position(planet, jd)` | `jyotish_orbital_compute_position(&p, planet, jd, err)` |
| `orbital::orbital_period_days(a)` | `jyotish_orbital_period_days(a)` |
| `orbital::orbital_velocity_km_s(r, a)` | `jyotish_orbital_velocity_km_s(r, a)` |
| `HeliocentricState` | `JyotishHeliocentricState { position: f64[3]; velocity: f64[3]; }`, in au and au a day |
| `FalakOrbitalElements` | falak's own `FalakOrbitalElements`, which falak's bundle brings |

- **The module's name stays in front** of each, since `compute_position` is the core's too.
- **A refusal is 1.1.0's**: a failure of falak's solver or of its state is `JYOTISH_ERR_MATH`, with falak's own text after "Kepler solver: "
  or "state vector: "; of its elements `JYOTISH_ERR_INVALID_PARAMETER`, after "orbital elements: "; the Sun and the Moon are
  `JYOTISH_ERR_INVALID_PARAMETER`.
- **The period and the speed give no code**, and answer a NaN where falak has none: an axis or a distance that is not positive, or a
  distance the orbit does not reach (row 8).
- **Two numbers move.** μ☉ is falak's, DE440's, so every speed is 8.8e-11 of itself faster (A25). The period is Kepler's third law for a body
  of the Sun, 2π √(a³/μ☉), where 1.1.0 scaled the Earth's sidereal year, which holds the Earth's own mass: every period is 1.47e-6 of itself
  longer, 46 s at 1 au and 3.2 hours at Pluto's distance (A26).
- **The places are two-body orbits**, as 1.1.0 documents: against DE440 they are within 0.85′ for Mercury and 14′ for Saturn over 1850–2050.
  For a planet's place, the core's `jyotish_compute_position` is better by four orders of magnitude; the bridge's value is the state.

## What comes out different

**The last digits of everything** (row 10). 2.0.0 rounds every transcendental function correctly, where 1.1.0 took its platform's. Results are
the same on every target, and differ from 1.1.0's in the last digits.

**Past the last digits, every difference is a correction.** ADR 002 has them as its rows A1 to A26, each with what it moves. If you pinned a
number of 1.1.0's, look for its function here:

| What | Moves by | Rows |
|---|---|---|
| Stations: `next_station`, `next_retrograde_station` | up to 17 minutes for Mercury, 4 for Venus, 3 for Mars | A1 |
| Rise, transit and set | the Moon by up to 30 s at 60° N, the Sun by 5 s | A2, A5 |
| `NAVIGATIONAL_STARS` | **Diphda, whose place was 3.8° wrong**; six others by up to 5″ | A3 |
| ΔT before 1955 | 2 s in 1600, 12 s in 1000, 49 s at year 0 | A4 |
| Apparent places of the planets, and searches on them | up to 0.06″ from more terms of VSOP87D, 0.03″ from the equinox of the date, 0.004″ from the light-time | A10, A12, A13 |
| Greatest elongations | up to 3.4 s | A15 |
| Far from J2000.0: `vsop87d_to_iau2006`, sidereal time, aberration | 0.24″ at ten centuries, 0.02″ at five, 0.05″ in 1500 | A6, A7, A8 |
| Angles beside 0°, 180° and the poles | 0.004″, and only there | A16 |
| The Moon from a place on the Earth: `correct_lunar_position` | up to 0.12″, since 2.0.1 | A17 |
| The Ascendant and its houses past the polar circles | 180° for a part of the day, since 2.0.1 | A22 |
| Rises and sets on the first and last days of a polar night or day | stays under ten minutes, since 2.0.1 | A23 |
| Eclipses over 23,000 years off | refused or no longer skipped, since 2.0.1 | A24 |
| The bridge's `orbital_period_days` and `orbital_velocity_km_s` | the period 46 s longer at 1 au, 1.47e-6 of itself; the speed 8.8e-11 of itself | A25, A26 |
| The Moon's series, Placidus's cusps, rounded constants, small separations | digits that no use will show | A8, A9, A14, A18 |

**1.1.0's documentation gave some accuracies as better than they are** (A11): the Moon of Meeus's chapter 47 is within 17″ at worst, not 6″, and
six bodies' worst places were found on 40 dates, which is too few. The [README](../../README.md#accuracy) has what 2.0.0 was measured to do.

**A search goes on** (A19 to A21, since 2.0.1). Asked again from the date it gave, it gives the next event, so a loop over a year's events needs no
nudge. 1.1.0 gives the same event about half the time. If you add a day to the date yourself, you can stop. An event that soon follows
another is no longer passed over, so a list of conjunctions or ingresses can be longer than 1.1.0's.

**`next_ingress` always returns** (row 20). At a date some 10¹³ years off, 1.1.0 never did. Every search refuses such a date now.

## Speed

Correct rounding costs time. The [benchmarks](../benchmarks-rust-v-cyrius.md) set all 49 beside 1.1.0's, whose record is a rough guide. Half of them take
2.3 times as long or less, and all but one under 4.5 times. That one is rise, transit and set: it takes 193 µs where 1.1.0 took 20, since it
uses apparent places now (A5). Ten are faster, the next eclipse by seven to eight times.
