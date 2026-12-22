# Benchmarks: Rust 1.1.0 and the Cyrius port

The Rust column is 1.1.0's own record (`rust-old/bench-history.csv`), taken 2026-12-13T05:55:40Z at commit `6c30f82-dirty`. It is never re-run: no
Rust is built here. **Read it as a rough guide.** 1.1.0's CHANGELOG calls the machine heavily loaded, and five small functions that
read no series took 2.1 to 3.6 times as long in this record as in the one two hours before it.

The Cyrius column is filled as each module lands, on a quiet host, with the load average beside it. Speed is measured and never
gated.

| Benchmark | Rust 1.1.0 | Cyrius |
|---|---:|---:|
| `planet_display` | 48.2 ns | 45 ns |
| `planet_serialize` | 43.4 ns | 81 ns |
| `planet_deserialize` | 68.9 ns | 268 ns |
| `gregorian_to_jdn` | 17.7 ns | 15 ns |
| `jdn_to_gregorian` | 11.1 ns | 31 ns |
| `gregorian_to_jd` | 20.3 ns | 33 ns |
| `gmst_degrees` | 34.5 ns | 27 ns |
| `unix_to_jd` | 2.4 ns | 5 ns |
| `delta_t` | 60.9 ns | 53 ns |
| `solar_longitude` | 4.57 µs | 17.3 µs |
| `solar_position` | 8.55 µs | 29.0 µs |
| `lunar_longitude` | 15.86 µs | 37.1 µs |
| `lunar_position` | 29.63 µs | 69.8 µs |
| `elp2000_coordinates` | 29.73 µs | 68.3 µs |
| `mars_position` | 29.18 µs | 107.7 µs |
| `all_planet_positions` | 206.84 µs | 501.9 µs |
| `nutation_components` | 2.62 µs | 9.0 µs |
| `true_obliquity` | 2.64 µs | 9.0 µs |
| `nutation_components_2006a` | 118.46 µs | 186 µs |
| `vsop87_earth` | 12.04 µs | 26.0 µs |
| `top2013_saturn` | 43.74 µs | 71.4 µs |
| `vsop87_jupiter` | 27.82 µs | 62.7 µs |
| `apparent_mars` | 64.05 µs | 280 µs |
| `apparent_sun` | 14.38 µs | 38.6 µs |
| `apparent_moon` | 42.81 µs | 79.7 µs |
| `apply_aberration` | 192.3 ns | 300 ns |
| `light_time_correction` | 133.76 µs | 469 µs |
| `placidus_houses` | 3.77 µs | 3.62 µs |
| `whole_sign_houses` | 283.5 ns | 750 ns |
| `sun_rise_set` | 20.19 µs | 193 µs |
| `next_vernal_equinox` | 122.63 µs | 287 µs |
| `lunar_phase_angle` | 58.46 µs | 90.7 µs |
| `next_full_moon` | 1.21 ms | 1.20 ms |
| `next_solar_eclipse` | 26.23 µs | 3.16 µs |
| `next_lunar_eclipse` | 11.24 µs | 1.68 µs |
| `elongation_from_sun` | 39.93 µs | 122 µs |
| `next_greatest_elongation_mercury` | 5.25 ms | 15.2 ms |
| `next_opposition_mars` | 9.13 ms | 34.1 ms |
| `refraction_bennett` | 43.5 ns | 146 ns |
| `refraction_saemundsson` | 47.7 ns | 146 ns |
| `refraction_with_conditions` | 55.5 ns | 152 ns |
| `find_star` | 2.39 µs | 603 ns |
| `brightest_stars_10` | 2.39 µs | 65 ns |
| `star_position_at` | 41.8 ns | 89 ns |
| `sidereal_sign` | 3.59 µs | 8.7 µs |
| `find_all_aspects` | 79.0 ns | 145 ns |
| `daily_motion_mars` | 119.44 µs | 518 µs |
| `next_ingress_mars` | 612.87 µs | 2.40 ms |
| `icrs_to_mean_ecliptic_matrix` | 211.8 ns | 943 ns |

## Notes on the Cyrius column

- **M1 part 2, 2026-12-20** (`tests/planet.bcyr`; load average 5.7 before and after, falling from a gate run that had just ended, nothing else running):
  `planet_display`, `planet_serialize` and `planet_deserialize`. The port writes into a buffer its caller owns, where each Rust iteration allocates a String.
  Its read is 3.9 times 1.1.0's: it parses the document into bayan's tree and then looks the variant up, where serde_derive's visitor reads it in one pass.
- **M2 part 1, 2026-12-20** (`tests/calendar.bcyr`; load average 1.9 before and after): the dates, `gmst_degrees`, `unix_to_jd` and `delta_t`. Each figure has a
  call through a function pointer and its arguments' loads from globals in it, a few nanoseconds that criterion's `black_box` does not cost.
- **M2 part 2, 2026-12-20** (`tests/nutation.bcyr`; load average 1.0 before and after, two runs within 1 %): `nutation_components`, `true_obliquity` and
  `nutation_components_2006a`. P6 put their floors at 7.4 µs and 130.6 µs: 77 and 1,365 correctly rounded sin_cos and twice as many Kahan additions. IAU
  2000B took 13.2 µs with a sine and a cosine apiece, as 1.1.0 writes them; one sin_cos gives the same bits. Above the floor of 2006A are the term's argument
  and its reduction by Rust's `%`, which 1.1.0 makes too.
- **M2 part 3, 2026-12-20** (`tests/frames.bcyr`; two runs at 943 ns, load average 3.5 after them): `icrs_to_mean_ecliptic_matrix`. P6's floor is 621 ns: seven
  correctly rounded sin_cos and a sine, three of them for the frame bias, which 1.1.0 computes on every call and so does the port. The rest is six matrix products.
  Written as loops they brought it to 1.19 µs.
- **M3 part 1, 2026-12-20** (`tests/vsop87.bcyr`; load average 1.2): `vsop87_earth` and `vsop87_jupiter`, within 2 % of P6's floors, 25.7 µs and 61.7 µs: a correctly
  rounded cosine and a Kahan addition a term, 360 and 866 of them. The tables have 27 % and 20 % more terms than 1.1.0's for these two (A10).
- **M3 part 2, 2026-12-20** (`tests/top2013.bcyr`; two runs, load average 1 to 3): `top2013_saturn`. P6's floor is 68.9 µs: 7,163 Kahan additions, which are most of it,
  3,151 complex products, 13 sin_cos and 5 atan2. It took 75.4 µs with the terms read by index, and takes 71.4 µs with them walked by a pointer.
- **M3 part 3, 2026-12-20** (`tests/elp2000.bcyr`; two runs, 69.2 and 68.3 µs, load average 1.5 to 2.8): `elp2000_coordinates`. P6's floor is 47.6 µs: 6,663 complex
  products, 2,963 Kahan additions and 13 sin_cos. The rest is finding each factor's place. It took 89 µs with the places read by index; written out for each count
  of factors, the products gained 3 % more, which was not worth the code.
- **M4 parts 1 and 2, 2026-12-20** (`tests/sun.bcyr`, `tests/moon.bcyr`, `tests/planetary.bcyr`; the least window, load average 3.3, falling, with another
  program's work beside it): the Sun's and the Moon's two each, `mars_position` and `all_planet_positions`. P6's floors are 15.7, 25.9, 25.2, 47.6, 96.7 and
  625.2 µs. The last is under its floor because the port evaluates the Earth once for the eight planets, where 1.1.0, and so P6's count, does it eight times.
- **M4 part 3, 2026-12-20** (`tests/aberration.bcyr`; load average 3.2, another program's work beside it; a second run gave 318 ns and 499 µs): `apply_aberration`,
  P6's floor for which is 240 ns, three sin_cos; and `light_time_correction`, whose two functions are 1.1.0's bench's: Mars's geocentric place, asked four times, and
  the Earth's, once.
- **M4 part 4, 2026-12-20** (`tests/apparent.bcyr`; the least window, load average 4.2, another program's work beside it): `apparent_mars`, `apparent_sun` and
  `apparent_moon`. P6's floors are 250.5, 33.3 and 54.9 µs. Mars's light-time goes to 1e-9 day (A13), a pass or two more than 1.1.0's.
- **M5 part 1, 2026-12-20** (`tests/refraction.bcyr`, `tests/star.bcyr`; the least window, load average 2 to 3): refraction is a correctly rounded tangent, 123 ns by
  P6, and a little arithmetic; a star's place a cosine, 63 ns. `find_star` compares names where 1.1.0 makes a lower-case copy of each, and `brightest_stars_10` copies
  from an order that is generated, where 1.1.0 sorts the 58 at each call.
- **M5 part 3, 2026-12-20** (`tests/zodiac.bcyr`; the least window, load average 1; a second run gave 9.1 µs): `sidereal_sign` is one IAU 2000B nutation, 77 sin_cos,
  and P6's floor for it is 7.4 µs.
- **M5 part 4, 2026-12-20** (`tests/house.bcyr`, `tests/aspect.bcyr`; the least window, load average 1; a second run, beside other work,
  gave 3.77 µs, 783 ns and 147 ns): `placidus_houses` is under P6's floor of 4.0 µs, which counts
  1.1.0's passes, because Newton's method takes fewer (A14). 1.1.0's bench gives the obliquity as −0.1°, where either takes few. `whole_sign_houses` has a floor of
  572 ns, the two angles'. `find_all_aspects` makes its list and frees it, as Rust's does.
- **M6 part 1, 2026-12-20** (`tests/event.bcyr`, `tests/phase.bcyr`; the least window, load average 2): `next_vernal_equinox` is some eight apparent places of the Sun,
  nutation and all, and `next_full_moon` thirteen elongations. P6's table in `port-parity.md` has their floors.
- **M6 part 2, 2026-12-20** (`tests/transit.bcyr`; the least window, load average 1.6): `daily_motion_mars` is two apparent places of Mars, and `next_ingress_mars`
  nine. P6's floors for them are 501 µs and 2.3 ms: Mars's series are the longest of the inner planets', and each term is a correctly rounded cosine.
- **M6 part 3, 2026-12-20** (`tests/phenomena.bcyr`; the least window, load average 1.2): P6's floors are 116 µs, 13.8 ms and 30.4 ms. The greatest elongation steps a
  day at a time to the top and then finds the zero of the rate, four elongations a pass (A15).
- **M6 part 4, 2026-12-20** (`tests/riseset.bcyr`; the least window, load average 1.1): `sun_rise_set` is five apparent places of the Sun, each with an IAU 2000B
  nutation, where 1.1.0 has three geometric ones and none (A5). P6's floor for that is 172 µs.
- **M6 part 5, 2026-12-20** (`tests/eclipse.bcyr`; the least window, load average 2.8): both are far under P6's floors of 29 and 15 µs, which count ELP/MPP02's distance
  for each lunation, as 1.1.0 has it. The port asks for it only where a magnitude needs it, at a central solar eclipse, and the first after J2000.0 is partial.
- **M7, 2026-12-21** (`tests/jpl.bcyr`; the least window, load average 0.2): the kernel reader, of which 1.1.0 has no bench, so there is no Rust figure. On a small
  kernel with DE440's numbers of coefficients: the Moon from the Earth 1.17 µs from the records held and 3.02 µs with both read again, a seek and a read each; Mars's
  apparent place 13.9 µs, over half of it the IAU 2000B nutation; opening a kernel of five segments and closing it 11.8 µs.
- **The repairs of 2.0.1, 2026-12-21** (12 suites, 23 figures; 2.0.0's tree and the repaired one by turns, twice each, the least window, load average 7 falling to 3): two are
  slower. `next_ingress_mars` is 2.97 ms beside 2.68, for one apparent place of Mars more, a step before the date (A21); and `whole_sign_houses` 0.79 µs beside 0.71, for the
  arc from the Midheaven (A22). The other 21 are within the two trees' noise, which was up to 10 % that day, mostly in the repaired one's favour. The table keeps each module's
  figure from when it landed.
- **The bridge to falak, 2.1.0, 2026-12-21** (`tests/orbital.bcyr`; the least window of two runs, load average 0.1): 1.1.0 has no bench of its `orbital` module, so there is no
  Rust figure. `orbital_solve_kepler` 973 ns, falak's solver and its true anomaly; `orbital_heliocentric_state_mars` 1.23 µs, that, falak's check of the elements and the
  state from them; `orbital_compute_position_mars` 3.13 µs, Mars's state and the Earth's and the precession to the date; `orbital_period_days` 33 ns and
  `orbital_velocity_km_s` 38 ns, a square root each.
