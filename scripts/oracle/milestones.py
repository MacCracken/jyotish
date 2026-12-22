"""Which milestone carries each item of the spec (port plan §5), and which modules have landed.

`LANDED` is the one list a module's part edits: surface_parity.py then requires the module's whole surface, and
rust_test_ledger.py its tests and benches. (falak 2.0.1's script, for jyotish's modules.)
"""

# Module files whose part has landed, and "M8" for the integration tests and the documentation's examples.
LANDED = ["num.rs", "coords.rs", "error.rs", "planet.rs", "lib.rs", "logging.rs", "calendar.rs", "delta_t.rs", "nutation.rs", "nutation/iau2000a.rs", "frames.rs",
          "vsop87/mod.rs", "top2013/mod.rs", "elp2000/mod.rs", "sun.rs", "moon.rs", "planetary.rs",
          "aberration.rs", "apparent.rs", "star.rs", "refraction.rs", "parallax.rs", "physical.rs", "zodiac.rs",
          "house.rs", "aspect.rs", "event.rs", "phase.rs", "transit.rs", "phenomena.rs", "riseset.rs", "eclipse.rs",
          "jpl/mod.rs", "jpl/daf.rs", "M8", "orbital.rs"]

ORDER = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "2.1.0"]
FILES = {
    "error.rs": "M1", "logging.rs": "M1", "lib.rs": "M1", "num.rs": "M1", "planet.rs": "M1", "coords.rs": "M1",
    "calendar.rs": "M2", "delta_t.rs": "M2", "nutation.rs": "M2", "nutation/iau2000a.rs": "M2", "frames.rs": "M2",
    "vsop87/mod.rs": "M3", "top2013/mod.rs": "M3", "elp2000/mod.rs": "M3",
    "sun.rs": "M4", "moon.rs": "M4", "planetary.rs": "M4", "aberration.rs": "M4", "apparent.rs": "M4",
    "star.rs": "M5", "refraction.rs": "M5", "parallax.rs": "M5", "physical.rs": "M5", "zodiac.rs": "M5", "house.rs": "M5", "aspect.rs": "M5",
    "event.rs": "M6", "phase.rs": "M6", "transit.rs": "M6", "phenomena.rs": "M6", "riseset.rs": "M6", "eclipse.rs": "M6",
    "jpl/mod.rs": "M7", "jpl/daf.rs": "M7",
    "orbital.rs": "2.1.0"}                                  # the falak bridge, after the audit (D9, ADR 008)

# What stands before a module's public constants, where it is not JYOTISH_ (D6).
CONST_PREFIX = {"jpl/mod.rs": "JYOTISH_NAIF_"}

# The test files that belong to one module's part: the sky gate opens with the apparent places, and the kernel's tests need the reader.
TESTS = {"src/jpl/tests.rs": "jpl/mod.rs", "tests/accuracy.rs": "apparent.rs", "tests/jpl.rs": "jpl/mod.rs"}

# The file each criterion bench measures, read from benches/benchmarks.rs. Most names are not the function's.
BENCHES = {
    **dict.fromkeys(("planet_display", "planet_serialize", "planet_deserialize"), "planet.rs"),
    **dict.fromkeys(("gregorian_to_jdn", "jdn_to_gregorian", "gregorian_to_jd", "gmst_degrees", "unix_to_jd"), "calendar.rs"),
    "delta_t": "delta_t.rs", **dict.fromkeys(("solar_longitude", "solar_position"), "sun.rs"),
    **dict.fromkeys(("lunar_longitude", "lunar_position"), "moon.rs"), "elp2000_coordinates": "elp2000/mod.rs",
    **dict.fromkeys(("mars_position", "all_planet_positions"), "planetary.rs"),
    **dict.fromkeys(("nutation_components", "true_obliquity", "nutation_components_2006a"), "nutation.rs"),
    **dict.fromkeys(("vsop87_earth", "vsop87_jupiter"), "vsop87/mod.rs"), "top2013_saturn": "top2013/mod.rs",
    **dict.fromkeys(("apparent_mars", "apparent_sun", "apparent_moon"), "apparent.rs"),
    **dict.fromkeys(("apply_aberration", "light_time_correction"), "aberration.rs"),
    **dict.fromkeys(("placidus_houses", "whole_sign_houses"), "house.rs"), "sun_rise_set": "riseset.rs", "next_vernal_equinox": "event.rs",
    **dict.fromkeys(("lunar_phase_angle", "next_full_moon"), "phase.rs"),
    **dict.fromkeys(("next_solar_eclipse", "next_lunar_eclipse"), "eclipse.rs"),
    **dict.fromkeys(("elongation_from_sun", "next_greatest_elongation_mercury", "next_opposition_mars"), "phenomena.rs"),
    **dict.fromkeys(("refraction_bennett", "refraction_saemundsson", "refraction_with_conditions"), "refraction.rs"),
    **dict.fromkeys(("find_star", "brightest_stars_10", "star_position_at"), "star.rs"), "sidereal_sign": "zodiac.rs",
    "find_all_aspects": "aspect.rs", **dict.fromkeys(("daily_motion_mars", "next_ingress_mars"), "transit.rs"),
    "icrs_to_mean_ecliptic_matrix": "frames.rs"}


def of_test(file, test):
    """(milestone, due) of a Rust test: its module's. An integration test or a documentation example is M8's, but the bridge's are 2.1.0's."""
    own = TESTS.get(file, file.removeprefix("src/"))
    if own in FILES and (FILES[own] == "2.1.0" or not test.startswith("doc ")):
        return FILES[own], own in LANDED
    return "M8", "M8" in LANDED


def of_bench(name):
    """(milestone, due) of a criterion bench."""
    return FILES[BENCHES[name]], BENCHES[name] in LANDED
