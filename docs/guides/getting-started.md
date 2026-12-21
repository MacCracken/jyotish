# Getting started with jyotish

## Use it

Add the bundle to your `cyrius.cyml` and call it. The [migration guide](migration-2.0.md#getting-the-library) has the manifest and a first
program, and says what each part of the Rust crate became.

The [examples](../examples/) run as they are from the root of this repository:

```sh
cyrius build docs/examples/a_day.cyr build/a_day && ./build/a_day
```

| Example | Shows |
|---|---|
| `a_day` | the Sun, the Moon and Mars at noon on a day, the next lunar eclipse, and the Moon's phase |
| `jpl_kernel` | a JPL kernel: its segments, the Moon's state from the Earth, and Mars's apparent place |

Each prints its `.expected` file, which comes from the accurate model, and the gates compare the two on three targets.

## What the numbers are

- **Angles** are in degrees, **distances** in au, or in km where a name says so.
- **Dates** are Julian dates of TT, unless a name or comment says UT1. TT is some 69 s ahead of a clock's time now;
  `jyotish_ut1_to_tt` takes one to the other.
- **Longitudes** are on the ecliptic, from the mean equinox of the date, IAU 2006. An apparent place is from the true equinox.
- **A function that can fail** returns a code, `JYOTISH_ERR_NONE` (0) when it did not.

A chart of a time and a place, from sidereal time to houses and aspects:

```cyrius
# Midnight UT, 2026 January 1, in Varanasi: 25.32° N, 82.99° E.
var ut: f64[1];
if (jyotish_gregorian_to_jd(&ut, 2026, 1, 1, 0, 0, 0.0, 0) != JYOTISH_ERR_NONE) { return 1; }
var tt: f64 = jyotish_ut1_to_tt(ut[0]);
var lst: f64 = jyotish_local_sidereal_time(ut[0], 82.99);

var houses: JyotishHouseCusps;
var system = JYOTISH_HOUSE_SYSTEM_PLACIDUS;
if (jyotish_compute_houses(&houses, system, lst, 25.32, jyotish_true_obliquity(tt), 0) != JYOTISH_ERR_NONE) { return 1; }

# The Moon's sign, and her sign by Lahiri's ayanamsa.
var moon: JyotishTypedPosition;
jyotish_apparent_moon(&moon, tt);
var m: JyotishPlanetaryPosition = moon.position;
var tropical: JyotishSignPosition;
var sidereal: JyotishSignPosition;
jyotish_tropical_sign(&tropical, m.longitude_deg);
jyotish_sidereal_sign(&sidereal, m.longitude_deg, tt);

# The strongest aspect of the Sun and Venus, if there is one: a conjunction, five days before it is exact.
var sun: JyotishTypedPosition;
var venus: JyotishTypedPosition;
jyotish_apparent_sun(&sun, tt);
if (jyotish_apparent_position(&venus, JYOTISH_PLANET_VENUS, tt, 0) != JYOTISH_ERR_NONE) { return 1; }
var s: JyotishPlanetaryPosition = sun.position;
var v: JyotishPlanetaryPosition = venus.position;
var aspect: JyotishAspect;
if (jyotish_find_aspect(&aspect, s.longitude_deg, v.longitude_deg) == 0) { return 1; }
if (aspect.kind != JYOTISH_ASPECT_KIND_CONJUNCTION) { return 1; }
fmt_float(aspect.separation, 1);                # 1.4
println(" degrees apart");
```

## Work on it

```sh
cyrius deps                                            # vendors the pinned stdlib into lib/
python3 -I -B scripts/oracle/published.py --fetch .    # the publishers' own files, once (73 MB, at pinned hashes)
python3 -I -B scripts/oracle/gen.py --write .          # writes the golden corpus the tests replay
cyrius test                                            # runs tests/*.tcyr
bash scripts/gates.sh                                  # every gate, on three targets: what CI runs
```

- `src/<module>.cyr`: the library's modules, in dependency order in `cyrius.cyml` `[lib]`. No `src/` file includes another. `src/main.cyr` is a
  binary that links none of them.
- `tests/`: suites (`.tcyr`), benchmarks (`.bcyr`) and fuzz harnesses (`.fcyr`).
- `scripts/oracle/`: the reference, in Python and MPFR.
- `rust-old/`: the frozen Rust 1.1.0 crate, which says what the port had to carry. It is not the reference: correct values come from the three
  accuracy gates ([ADR 003](../adr/003-three-gates-truth-bits-sky.md)).

To add a module:

1. Write its truth from definitions and cited sources, and its Python model, before any Cyrius.
2. Run the truth gate on the model.
3. Write `src/<module>.cyr` from the model and append it to `[lib]`.
4. Add its golden rows, its rows against DE441, its tests and benches, JSON round trips and range edges.
5. Run `bash scripts/gates.sh`, then update `state.md` and the CHANGELOG.
