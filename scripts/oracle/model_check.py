"""The model against the Rust text it transcribes, function by function (ADR 003).

    python3 -I -B scripts/oracle/model_check.py      # exit 1 on a difference with no reason

For every library fn of the modelled files, the Python twin must spell the same float literals (as binary64 values, with their counts) and make
the same number of calls to each math method and to each fn of these files. A dropped term, a changed digit, a wrong exponent or a call to the
neighbouring function shows here; a swapped operand does not, and is what the truth gate and the ported tests are for. Where the port changes a
formula, model/v110.py holds 1.1.0's own and is the twin. Numbers a twin takes from their published source are constants.py's to compare, so
SOURCED lists those fns and only their calls are compared here. ALLOWED names the fns whose two texts must differ, each with its reason, and how.
(falak 2.0.1's model_check.py, adapted.)
"""
import ast
import importlib
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mpfr_ref as M  # noqa: E402
import rustsrc as R  # noqa: E402

FILES = {f"{n}.rs": f"{n}.py" for n in ("aberration", "apparent", "aspect", "calendar", "coords", "delta_t", "eclipse", "event", "frames", "house", "moon", "nutation",
                                        "orbital", "parallax", "phase", "phenomena", "physical", "planetary", "refraction", "riseset", "star", "sun", "transit",
                                        "zodiac")}
FILES |= {"num.rs": "summing.py", "nutation/iau2000a.rs": "nutation.py", "elp2000/mod.rs": "elp2000.py", "vsop87/mod.rs": "vsop87.py", "top2013/mod.rs": "top2013.py",
          "jpl/mod.rs": "spk.py", "jpl/daf.rs": "spk.py"}
MATH = {"abs_": "abs", "max_": "max", "min_": "min", "round_": "round", **{n: n for n in (
    "sin", "cos", "sin_cos", "tan", "asin", "acos", "atan", "atan2", "hypot", "sqrt", "floor", "ceil", "rem_euclid", "copysign", "signum", "to_radians", "to_degrees",
    "clamp")}}

# Calls the model does not spell: a constructor is a tuple, a collection is Python's, an enum's accessor is a dict, the error text is checked by its own rows, and a Kahan sum's
# parts are one class in both.
SILENT = {"PlanetaryPosition::new", "KahanSum::new", "Term::new", "Powers::new", "ExpTable::new", "total_cmp", "fmt", "bad", "index", "format_error", "is_finite", "f64", "i32", "word",
          "default_orb", "angle", "mean_motion", "target_longitude", "target_elongation", "station_threshold", "is_inner_planet", "is_outer_planet", "naif_id",
          "mean_elements_j2000"}
# The same helper under the model's name: (file, Rust's) → the model's.
ALIAS = {("event.rs", "longitude_of"): "aberrated_lon_lat", ("event.rs", "signed_angle_diff"): "half_turn", ("phase.rs", "signed_angle_diff"): "half_turn",
         ("phenomena.rs", "solar_longitude"): "longitude_at", ("transit.rs", "longitude_at"): "apparent_longitude", ("elp2000/mod.rs", "v"): "series",
         ("elp2000/mod.rs", "u"): "series", ("elp2000/mod.rs", "r"): "series", ("jpl/mod.rs", "eval_segment"): "evaluate", ("jpl/mod.rs", "state_et"): "state_vector",
         ("eclipse.rs", "next_solar_eclipse"): "next_eclipse", ("eclipse.rs", "next_lunar_eclipse"): "next_eclipse"}
# The fns whose numbers the model takes from the published source: constants.py compares 1.1.0's with it, digit by digit.
SOURCED = {(f"{f}.rs", n) for f, names in {
    "calendar": "gmst_degrees", "coords": "mean_obliquity", "delta_t": "delta_t", "apparent": "sun_aberrated moon_light_time_corrected",
    "frames": "frame_bias_matrix fk5_to_icrs_matrix vsop87_to_fk5", "nutation": "el elp f_arg d_arg om nutation_components precession_longitude precession_equatorial "
    "precession_ecliptic annual_precession_rate precession_longitude_meeus", "nutation/iau2000a": "nut00a nut06a", "physical": "equatorial_diameter_km",
    "moon": "mean_longitude mean_elongation sun_mean_anomaly moon_mean_anomaly argument_of_latitude eccentricity_correction",
    "sun": "mean_longitude_meeus mean_anomaly_meeus equation_of_center_meeus solar_longitude_meeus solar_distance_au_meeus",
    "top2013/mod": "top2013_to_icrs_matrix", "zodiac": "lahiri_ayanamsa"}.items() for n in names.split()}
# The fns whose formula the port changes: 1.1.0's own is in v110.py, under this name.
V110 = {(f"{f}.rs", r): t for f, names in {
    "aberration": {n: n for n in ("light_time", "annual_aberration", "apply_aberration")}, "apparent": {"planet_aberrated": "planet_aberrated"}, "coords": {"ecliptic_to_equatorial": "ecliptic_to_equatorial"},
    "nutation": {n: n for n in ("precess_ecliptic_from_j2000", "precession_equatorial_meeus")}, "frames": {"vsop87d_to_iau2006": "vsop87d_to_iau2006"},
    "parallax": {"Observer::geocentric_params": "geocentric_params", "topocentric_moon": "topocentric_moon", "correct_lunar_position": "correct_lunar_position"},
    "aspect": {"angular_separation": "angular_separation"}, "sun": {"equation_of_time": "equation_of_time"},
    "physical": {n: n for n in ("apparent_diameter", "phase_angle", "elongation")},
    "phenomena": {n: n for n in ("elongation_from_sun", "next_greatest_elongation", "golden_section_max", "next_station")},
    "transit": {"next_retrograde_station": "next_retrograde_station"}, "house": {"placidus_cusp": "placidus_cusp", "ascendant": "ascendant"},
    "orbital": {n: n for n in ("orbital_period_days", "orbital_velocity_km_s")},
    "riseset": {n: n for n in ("equatorial_position", "rise_set_transit", "normalize_m", "interpolate", "interpolate_angle", "DayContext::hour_angle_dec",
                               "DayContext::excess", "DayContext::transit", "DayContext::crossing")}}.items() for r, t in names.items()}
RENAMED = {("star.rs", "Star::position_at"): "position_at", **{("num.rs", f"KahanSum::{n}"): f"Kahan::{n}" for n in ("add", "sum")},
           ("elp2000/mod.rs", "Powers::new"): "Powers::__init__", ("top2013/mod.rs", "ExpTable::new"): "ExpTable::__init__",
           ("nutation/iau2000a.rs", "arcsec_poly"): "_arcsec", ("nutation/iau2000a.rs", "argument"): "_argument",
           ("jpl/mod.rs", "SpkSegment::start_jd"): "start_jd", ("jpl/mod.rs", "SpkSegment::end_jd"): "end_jd", ("jpl/mod.rs", "SpkFile::eval_segment"): "SpkFile::evaluate",
           ("jpl/daf.rs", "read_at"): "SpkFile::read_at", ("jpl/daf.rs", "read_index"): "SpkFile::read_index", ("jpl/daf.rs", "ChebLayout::read"): "SpkFile::read_layout",
           ("jpl/daf.rs", "ChebLayout::record_index"): "SpkFile::record_index", ("jpl/daf.rs", "ChebLayout::evaluate"): "SpkFile::evaluate"}
# (file, Rust fn) → why it has no Python twin of its own.
NO_TWIN = {(f"{f}.rs", n): why for f, names, why in (
    ("aspect", "AspectKind::angle AspectKind::default_orb", "the dicts ANGLE and ORB"), ("event", "Season::target_longitude mean_motion", "a dict"),
    ("phase", "LunarPhase::target_elongation", "a dict"), ("transit", "station_threshold", "a dict"), ("planetary", "mean_elements_j2000", "a dict from JPL's table"),
    ("jpl/mod", "naif_id", "a dict"), ("zodiac", "Sign::index Sign::cusp_longitude", "a place in SIGNS, and 30 times it"),
    ("zodiac", "Sign::element Sign::modality", "integers; gen.py's rows of the enums check them"),
    ("eclipse", "next_solar_eclipse next_lunar_eclipse", "next_eclipse with its flag"), ("event", "longitude_of", "aberrated_lon_lat's first value"),
    ("transit", "longitude_at", "apparent_longitude"), ("phenomena", "solar_longitude", "longitude_at of the Sun"),
    ("phenomena", "is_inner_planet is_outer_planet", "the tuple INNER"), ("event", "signed_angle_diff", "transit's half_turn"), ("phase", "signed_angle_diff", "transit's half_turn"),
    ("house", "equal_houses whole_sign_houses", "in compute_houses"), ("moon", "lunar_longitude lunar_latitude lunar_distance_km lunar_distance_au", "elp2000's, by name"),
    ("parallax", "Observer::new", "a tuple"), ("riseset", "standard_altitude", "in v110's rise_set_transit, and a new one in the port"),
    ("num", "KahanSum::new|<KahanSum as Default>::default", "Kahan's __init__"),
    ("nutation/iau2000a", "fal03 falp_mhb2000 faf03 fad_mhb2000 faom03 planetary_longitudes fapa03", "ERFA's numbers in ARGS, read by nut00a"),
    ("elp2000/mod", "Term::new", "tables()"), ("elp2000/mod", "Cx::mul", "written out"), ("elp2000/mod", "Powers::v Powers::u Powers::r", "series with the name"),
    ("top2013/mod", "Theory::is_consistent", "a compile-time check of the tables; gen.py's"),
    ("jpl/mod", "SpkFile::open SpkFile::internal_name SpkFile::segments", "SpkFile's fields"), ("jpl/mod", "dot", "aberration's"),
    ("jpl/daf", "Endian::word Endian::f64 Endian::i32 Endian::decode_words", "struct's"), ("jpl/daf", "detect_endian", "in read_index"),
    ("jpl/daf", "ChebLayout::record_offset", "in evaluate")) for n in names.split("|" if "Default" in names else " ")}
# (file, Rust fn) → ({literal or call: Rust's count less Python's}, why).
ALLOWED = {
    ('top2013/mod.rs', 'planet_heliocentric'): ({'julian_centuries()': 1, 'planet_heliocentric_j2000()': 1, 'precess_ecliptic_from_j2000()': 1},
        "planet_heliocentric_on, which also serves A12"),
    ('apparent.rs', 'apparent_position'): ({'normalize_degrees()': 1, 'nutation_longitude()': 1, 'planet_aberrated()': 1, 'tt_to_unix()': 1},
        "_apparent, the three functions' common end"),
    ('apparent.rs', 'planet_aberrated'): ({'sqrt()': 1},
        'unit() is a function, not a closure'),
    ('apparent.rs', 'apparent_sun'): ({'normalize_degrees()': 1, 'nutation_longitude()': 1, 'sun_aberrated()': 1, 'tt_to_unix()': 1},
        "_apparent, the three functions' common end"),
    ('apparent.rs', 'apparent_moon'): ({'moon_light_time_corrected()': 1, 'normalize_degrees()': 1, 'nutation_longitude()': 1, 'tt_to_unix()': 1},
        "_apparent, the three functions' common end"),
    ('apparent.rs', 'aberrated_lon_lat'): ({'moon_light_time_corrected()': 1, 'planet_aberrated()': 1, 'sun_aberrated()': 1},
        'aberrated() chooses the body'),
    ('calendar.rs', 'jdn_to_gregorian'): ({'clamp()': 1},
        '_clamp'),
    ('calendar.rs', 'jdn_to_julian'): ({'clamp()': 1},
        '_clamp'),
    ('event.rs', 'next_season'): ({'1e-08': -1, 'apparent_longitude()': -1, 'apparent_sun()': 1},
        "apparent_sun's longitude, which refuses nothing, and search_start (A19)"),
    ('event.rs', 'synodic_search_span'): ({'1.15': 1, '1.3': -1, '800.0': -1},
        "A20's window, and Mercury, Venus and the Sun among themselves"),
    ('event.rs', 'find_synodic_event'): ({'1e-08': -1, 'synodic_diff()': 2},
        'a closure, and search_start (A19)'),
    ('eclipse.rs', 'syzygy'): ({'0.00015437': 1, '0.002516': 1, '1.0': 1, '1.5e-07': 1, '7.3e-10': 1, '7.4e-06': 1},
        "mean_jde and eccentricity, which first_k has too (A24)"),
    ('zodiac.rs', 'tropical_sign'): ({'30.0': 2, 'min()': 1, 'normalize_degrees()': 1},
        'sign_of, which takes any number'),
    ('calendar.rs', 'day_of_week'): ({'rem_euclid()': 1},
        "Python's % of integers is Euclidean"),
    ('delta_t.rs', 'observed_delta_t'): ({'clamp()': 1, 'max()': -1, 'min()': -1},
        "an integer's clamp"),
    ('delta_t.rs', 'delta_t'): ({'long_term_parabola()': 1},
        "the polynomials are historic_delta_t's, which has the other parabola"),
    ('eclipse.rs', 'next_eclipse'): ({'classify_lunar()': 1, 'classify_solar()': 1},
        'one call with the chosen classifier'),
    ('eclipse.rs', 'eclipses_in_year'): ({'20.0': 1, 'next_eclipse()': 1},
        'one loop over the two kinds'),
    ('event.rs', 'synodic_diff'): ({'180.0': 2, '360.0': 2, 'half_turn()': -1},
        'half_turn, written out in Rust'),
    ('house.rs', 'compute_houses'): ({'30.0': -4, 'equal_houses()': 1, 'floor()': -1, 'normalize_degrees()': -2, 'whole_sign_houses()': 1},
        'equal_houses and whole_sign_houses written out'),
    ('house.rs', 'porphyry_houses'): ({'normalize_degrees()': 10},
        'the function under a short name'),
    ('house.rs', 'placidus_houses'): ({'90.0': 1, 'abs()': 1},
        'the limit is computed once'),
    ('moon.rs', 'e_power'): ({'abs()': -1, 'powi()': 1},
        'no multiple in the tables is past 2, so the power is never reached'),
    ('moon.rs', 'lunar_longitude_meeus'): ({'argument_of_latitude()': 1, 'deg_to_rad()': 4, 'eccentricity_correction()': 1, 'mean_elongation()': 1, 'moon_mean_anomaly()': 1, 'sun_mean_anomaly()': 1},
        '_args'),
    ('moon.rs', 'lunar_latitude_meeus'): ({'argument_of_latitude()': 1, 'deg_to_rad()': 4, 'eccentricity_correction()': 1, 'mean_elongation()': 1, 'moon_mean_anomaly()': 1, 'sun_mean_anomaly()': 1},
        '_args'),
    ('moon.rs', 'lunar_distance_km_meeus'): ({'argument_of_latitude()': 1, 'deg_to_rad()': 4, 'eccentricity_correction()': 1, 'mean_elongation()': 1, 'moon_mean_anomaly()': 1, 'sun_mean_anomaly()': 1},
        '_args'),
    ('nutation.rs', 'el'): ({'rem_euclid()': 1},
        '_linear'),
    ('nutation.rs', 'elp'): ({'rem_euclid()': 1},
        '_linear'),
    ('nutation.rs', 'f_arg'): ({'rem_euclid()': 1},
        '_linear'),
    ('nutation.rs', 'd_arg'): ({'rem_euclid()': 1},
        '_linear'),
    ('nutation.rs', 'om'): ({'rem_euclid()': 1},
        '_linear'),
    ('phase.rs', 'phase_angle'): ({'aberrated_lon_lat()': -1},
        'a closure called twice'),
    ('phase.rs', 'next_phase'): ({'1e-08': -1, '4.0': -1, 'half_turn()': 2, 'phase_angle()': 2},
        'a closure, the quarter month written out, and search_start (A19)'),
    ('phenomena.rs', 'golden_section_max'): ({'1e-06': -1},
        'a named tolerance in Rust'),
    ('phenomena.rs', 'next_station'): ({'1e-06': -1},
        'a named tolerance in Rust'),
    ('phenomena.rs', 'next_opposition'): ({'180.0': 2},
        'a closure called once for raw_elong and once less 180'),
    ('phenomena.rs', 'next_conjunction'): ({'180.0': 1, '360.0': 1, 'half_turn()': -1},
        'half_turn for d > 180 alone: d is in [0, 360)'),
    ('riseset.rs', 'rise_set_transit'): ({'gmst_degrees()': 1, 'standard_altitude()': 1},
        'gmst_degrees_110, and the altitudes written out'),
    ('riseset.rs', 'DayContext::transit'): ({'1e-08': -1},
        'a named tolerance in Rust'),
    ('riseset.rs', 'DayContext::crossing'): ({'1e-08': -2},
        'a named tolerance in Rust'),
    ('riseset.rs', 'interpolate_angle'): ({'180.0': 4, '360.0': 4, 'half_turn()': -2},
        'half_turn, written out in Rust'),
    ('sun.rs', 'equation_of_time'): ({'powi()': 1},
        'a square'),
    ('transit.rs', 'daily_motion'): ({'180.0': 2, '360.0': 2, 'half_turn()': -1},
        'half_turn, written out in Rust'),
    ('transit.rs', 'next_ingress'): ({'0.25': 1, '1.0': 2, '1200.0': 1, '12500.0': 1, '15.0': -6, '1e-08': -1, '2.0': 1, '3.0': 1, '30.0': -2, '3000.0': 1, '40.0': 1, '4500.0': 1, '5.0': 4, '6500.0': 1,
        '800.0': 1, 'abs()': -1, 'apparent_longitude()': 1, 'cusp_longitude()': 2, 'max()': -1, 'tropical_sign()': 2},
        "the steps and windows are SPAN's, the cusp is 30 times the sign's place, and the sign is told by the way from its middle, for A21"),
    ('nutation/iau2000a.rs', 'nut00a'): ({'argument()': 2, 'fad_mhb2000()': 1, 'faf03()': 1, 'fal03()': 1, 'falp_mhb2000()': 1, 'faom03()': 1, 'fapa03()': 1, 'planetary_longitudes()': 1},
        "_argument and the arguments' numbers from ARGS"),
    ('elp2000/mod.rs', 'Powers::new'): ({'1.0': -2, 'mul()': 1},
        'the complex product written out'),
    ('elp2000/mod.rs', 'Powers::term'): ({'mul()': 1},
        'the complex product written out'),
    ('elp2000/mod.rs', 'Powers::sum'): ({'add()': 4, 'term()': 4},
        'one loop over the four sums'),
    ('vsop87/mod.rs', 'earth_longitude'): ({'series()': -1},
        'series() reads the tables'),
    ('vsop87/mod.rs', 'earth_latitude'): ({'series()': -1},
        'series() reads the tables'),
    ('vsop87/mod.rs', 'earth_radius'): ({'series()': -1},
        'series() reads the tables'),
    ('vsop87/mod.rs', 'planet_heliocentric'): ({'evaluate_series()': 2, 'series()': -1},
        'series() reads the tables'),
    ('top2013/mod.rs', 'ExpTable::new'): ({'1.0': 1, '16.0': 1, 'cmul()': 2, 'sin_cos()': 2},
        'powers() is a method, so its body is not counted here'),
    ('top2013/mod.rs', 'evaluate'): ({'add()': 1, 'sum()': 1},
        "Kahan's add written out"),
    ('top2013/mod.rs', 'elliptic_elements'): ({'1.0': -1, 'evaluate()': 4},
        "one call with the planet's tables, and what is no ellipse is refused (ADR 002 row 22)"),
    ('jpl/mod.rs', 'SpkFile::eval_segment'): ({'chebyshev()': -1, 'decode_words()': 1, 'evaluate()': 1, 'record_offset()': 1},
        'one function with eval_segment, and the record is read in it'),
    ('jpl/daf.rs', 'read_index'): ({'add()': -1, 'detect_endian()': 1},
        "detect_endian written out, and a set's add"),
    ('jpl/daf.rs', 'ChebLayout::read'): ({'min()': -1},
        "a u64's saturation"),
    ('jpl/daf.rs', 'ChebLayout::evaluate'): ({'chebyshev()': 1, 'read_at()': -1, 'record_index()': -1, 'series()': 2},
        'one function with eval_segment, and the record is read in it'),
}


# The numbers of a Rust `match` that are a dict here: (file, fn) → (the module, its dict). Compared in order, an arm for several members counting once.
DICTS = {("transit.rs", "station_threshold"): ("transit", "THRESHOLD"), ("transit.rs", "next_ingress"): ("transit", "SPAN"), ("event.rs", "mean_motion"): ("event", "MEAN_MOTION"),
         ("event.rs", "Season::target_longitude"): ("event", "SEASONS"), ("phase.rs", "LunarPhase::target_elongation"): ("phase", "TARGET"),
         ("aspect.rs", "AspectKind::angle"): ("aspect", "ANGLE"), ("aspect.rs", "AspectKind::default_orb"): ("aspect", "ORB")}


def check_dicts():
    """The differences between those numbers and the Rust text's."""
    out = []
    for (file, fn), (module, name) in DICTS.items():
        got = [tuple(v) if isinstance(v, tuple) else (v,) for v in getattr(importlib.import_module(f"model.{module}"), name).values()]
        flat = lambda rows: [x for k, r in enumerate(rows) if k == 0 or r != rows[k - 1] for x in r]  # noqa: E731
        n = len(got[0])
        want = [M.from_decimal(x) for x in R.float_literals(file)[fn]]
        want = flat([tuple(want[k:k + n]) for k in range(0, len(want) // n * n, n)])
        if (want[:len(flat(got))] if name == "SPAN" else want) != flat(got):
            out.append(f"{file} {fn}: model.{module}.{name} has {flat(got)}, Rust {want}")
    return out


def python_fns(path):
    """{qualified name: (literals' bits counted, calls counted)} of a module's functions, nested ones in their parent."""
    out = {}

    def visit(node, owner):
        for n in node.body:
            if isinstance(n, ast.ClassDef):
                visit(n, n.name + "::")
            elif isinstance(n, ast.FunctionDef):
                lits, calls = Counter(), Counter()
                for x in ast.walk(n):
                    if isinstance(x, ast.Constant) and type(x.value) is float:
                        lits[M.bits(x.value)] += 1
                    if isinstance(x, ast.Call):
                        f = x.func
                        name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
                        calls[MATH.get(name) or name] += 1
                out[owner + n.name] = (lits, calls)
    visit(ast.parse(path.read_text(encoding="utf-8")), "")
    return out


def compare(want_l, want_c, got_l, got_c, known):
    diff = {f"{M.from_bits(b)!r}": want_l[b] - got_l[b] for b in want_l.keys() | got_l.keys() if b and want_l[b] != got_l[b]}
    diff |= {f"{k}()": want_c[k] - got_c[k] for k in want_c.keys() | got_c.keys() if k in known and want_c[k] != got_c[k]}
    return dict(sorted(diff.items()))


def main():
    known = ({n for f in FILES for c in R.fn_calls(f).values() for n in c} | set(MATH.values()) | set(ALIAS.values())) - SILENT
    old = python_fns(HERE / "model" / "v110.py")
    fns = same = 0
    problems, used = [], set()
    for file, name in FILES.items():
        py = python_fns(HERE / "model" / name)
        lits, calls = R.float_literals(file), R.fn_calls(file)
        for rust in calls:
            key = file, rust
            if rust.endswith("::fmt") or key in NO_TWIN:
                used.add(key)
                continue
            twin = V110[key] if key in V110 else RENAMED.get(key, rust)
            table = old if key in V110 else py
            if twin not in table:
                problems.append(f"{file}: {rust} has no twin in model/{'v110.py' if key in V110 else name}")
                continue
            fns += 1
            want_c = Counter()
            for name_, n in calls[rust].items():
                want_c[ALIAS.get((file, name_), name_)] += n
            diff = compare(Counter(M.bits(M.from_decimal(x)) for x in lits.get(rust) or []), want_c, *table[twin], known)
            if key in SOURCED:
                used.add(key)
                diff = {k: v for k, v in diff.items() if k.endswith("()")}
            want, why = ALLOWED.get(key, ({}, ""))
            if key in ALLOWED:
                used.add(key)
            if diff == want:
                same += not diff
            else:
                problems.append(f"{file} {rust}: Rust less Python {diff}" + (f", allowed {want}: {why}" if want else ""))
    problems += check_dicts()
    problems += [f"{k}: listed as an exception, and not one" for k in (*ALLOWED, *NO_TWIN, *SOURCED) if k not in used]
    for p in problems:
        print("  " + p)
    print(f"model_check: {fns} functions, {same} with the spec's literals and calls, {len(ALLOWED)} differ as listed, "
          f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
