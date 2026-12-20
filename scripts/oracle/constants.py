"""Probe P3, the constants: every number in jyotish 1.1.0's code against its published source (port plan §6).

    python3 -I -B scripts/oracle/constants.py --check .     # the audit: nothing differs but the listed changes
    python3 -I -B scripts/oracle/constants.py --list        # the changes and the guards, as Markdown
    python3 -I -B scripts/oracle/constants.py --stars .     # the star catalogue against Hipparcos (the downloaded files)
    python3 -I -B scripts/oracle/constants.py --self-test   # one digit changed in any audited number is reported

1.1.0's numbers come from spec_facts.txt and the sources' from published.txt, so --check needs neither rust-old/ nor the network. Every float
literal of the library is accounted for, function by function and in order, as one of:
- a number of a published source (SOURCES_OF), which must equal it;
- a listed change (CHANGES): 1.1.0's number is not its source's, with the reason and what it moves. A change that is no difference fails too;
- a guard (GUARDS): a tolerance, a step, a window or a convention. No source has it, and 1.1.0's number is ported;
- a number of units or of form (FORM): 2, 0.5, 60, 360, 3600. The truth gate derives each formula again (P4).
Signs are compared where a minus stands right before the literal; where Rust puts the sign elsewhere the list says `unsigned`.
The series tables are theories.py's. The held bridge, orbital.rs, is not looked at.
"""
import functools
import math
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mpfr_ref as M  # noqa: E402
import published as P  # noqa: E402
import rustsrc as R  # noqa: E402

FORM = {Decimal(x) for x in ("0", "1", "2", "3", "4", "0.5", "10", "15", "16", "24", "30", "45", "60", "90", "100", "180", "256", "270", "360", "1000", "3600",
                             "65536", "86400", "1000000", "540", "300", "135", "225", "315", "0.64")}
BODIES = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


@functools.cache
def sources_of():
    """{(file, fn): (the source's numbers in the order Rust writes them, the source, unsigned)}."""
    p, f, a, e = P.erfa_p06e(), P.erfa_frames(), P.erfa_arguments(), P.meeus_eclipse()
    sun, moon, oth, em, la = P.meeus_sun(), P.meeus_moon_series(), P.meeus_others(), P.espenak_meeus(), P.lahiri()
    seg = {int(k): v for k, v in em["segments"].items()}
    down = lambda c: list(reversed(c))  # noqa: E731
    keys, erfa, hip = "Meeus, ", "ERFA ", "JPL, Table 1"
    poly = lambda c: [x.split("/")[-1] for x in down(c)]  # noqa: E731 — `1/538841` is written 1.0 / 538_841.0
    dt = ["500", "500"]
    for start, origin in ((-500, False), (500, True), (1600, True), (1700, True), (1800, True), (1860, True), (1900, True), (1920, True)):
        end, zero, _, c = seg[start]
        dt += [str(end)] + ([zero] if origin else []) + c
    dt += [seg[1941][1], *seg[1941][3]]
    t1 = P.jpl_table1()
    out = {
        ("aberration.rs", "deflect_by_sun"): ([f["ldsun"]], erfa + "ldsun", False),
        ("aberration.rs", "annual_aberration"): ([sun["e"][0], sun["perihelion"][0]] * 2, keys + "23.2 and 25.4, at J2000.0", True),
        ("apparent.rs", "sun_aberrated"): ([sun["aberration"]], keys + "25.10", False),
        ("coords.rs", "mean_obliquity"): (down(P.erfa_obl06()), erfa + "obl06", False),
        ("delta_t.rs", "long_term_parabola"): (["-" + em["long"][2], "-" + em["long"][0], em["long"][1]], "Espenak & Meeus", False),
        ("delta_t.rs", "delta_t"): (dt, "Espenak & Meeus", True),
        ("eclipse.rs", "syzygy"): ([e["k"], *e["F"], *e["limit"], *e["jde"][1:], *e["M"], *e["Mp"], *e["Om"], *e["E"][1:], *e["F1"], *e["A1"], *e["solar_c"], *e["lunar_c"],
                                    *e["jmax"], *e["P"], *e["Q"], "-" + e["gamma"][0], *e["u"]], keys + "ch. 54", False),
        ("eclipse.rs", "classify_solar"): ([e["solar"][0], sun["sun"], sun["moon"], e["solar"][1], e["solar"][2], e["solar"][3], e["solar"][4], e["solar"][5], e["solar"][1]],
                                           keys + "ch. 54 and 55", False),
        ("eclipse.rs", "classify_lunar"): (e["lunar"], keys + "54.2, 54.3", False),
        ("frames.rs", "frame_bias_matrix"): ([f["eps0"], f["dpbias"], f["debias"], f["dra0"]], erfa + "bi00, bp00", False),
        ("frames.rs", "fk5_to_icrs_matrix"): (f["fk5"], erfa + "fk5hip", False),
        ("frames.rs", "vsop87_to_fk5"): (["-" + oth["fk5"][0], "-" + oth["fk5"][1], oth["fk5"][2], oth["fk5"][3], oth["fk5"][3]], keys + "32.3", False),
        ("moon.rs", "mean_longitude"): (poly(moon["L"]), keys + "47.1", True),
        ("moon.rs", "mean_elongation"): (poly(moon["D"]), keys + "47.2", True),
        ("moon.rs", "moon_mean_anomaly"): (poly(moon["Mp"]), keys + "47.4", True),
        ("moon.rs", "argument_of_latitude"): (poly(moon["F"]), keys + "47.5", True),
        ("moon.rs", "eccentricity_correction"): (down(moon["E"]), keys + "47.6", False),
        ("moon.rs", "lunar_longitude_meeus"): ([*moon["A"][0], *moon["A"][1], *moon["l"]], keys + "ch. 47", False),
        ("moon.rs", "lunar_latitude_meeus"): ([*moon["A"][0], *moon["A"][2], *moon["b"]], keys + "ch. 47", False),
        ("moon.rs", "lunar_distance_km_meeus"): ([moon["r0"]], keys + "ch. 47", False),
        ("nutation.rs", "el"): (a["b_el"], erfa + "nut00b", False), ("nutation.rs", "elp"): (a["b_elp"], erfa + "nut00b", False),
        ("nutation.rs", "f_arg"): (a["b_f"], erfa + "nut00b", False), ("nutation.rs", "d_arg"): (a["b_d"], erfa + "nut00b", False),
        ("nutation.rs", "om"): (a["b_om"], erfa + "nut00b", False),
        ("nutation.rs", "precession_longitude"): (down(p["pa"]), erfa + "p06e", False),
        ("nutation.rs", "precession_equatorial"): ([*p["zeta"], *p["z"], *p["theta"]], erfa + "p06e", False),
        ("nutation.rs", "precession_ecliptic"): ([*p["pia"], *p["bpia"]], erfa + "p06e", False),
        ("nutation.rs", "annual_precession_rate"): (["-5", *down(p["pa"])], erfa + "p06e, differentiated", True),
        ("nutation.rs", "precession_longitude_meeus"): (oth["p"], keys + "21.6", False),
        ("nutation/iau2000a.rs", "fal03"): (a["fal03"], erfa + "fal03", False), ("nutation/iau2000a.rs", "falp_mhb2000"): (a["a_elp"], erfa + "nut00a", False),
        ("nutation/iau2000a.rs", "faf03"): (a["faf03"], erfa + "faf03", False), ("nutation/iau2000a.rs", "fad_mhb2000"): (a["a_d"], erfa + "nut00a", False),
        ("nutation/iau2000a.rs", "faom03"): (a["faom03"], erfa + "faom03", False),
        ("nutation/iau2000a.rs", "planetary_longitudes"): ([x for k in ("me", "ve", "e", "ma", "ju", "sa", "ur") for x in a[f"fa{k}03"]], erfa + "fame03 to faur03", False),
        ("nutation/iau2000a.rs", "fapa03"): (a["fapa03"], erfa + "fapa03", False),
        ("nutation/iau2000a.rs", "nut00a"): ([x for k in ("al", "af", "ad", "aom", "alne") for x in a[f"a_{k}"]], erfa + "nut00a", False),
        ("nutation/iau2000a.rs", "nut06a"): (a["nut06a"], erfa + "nut06a", False),
        ("physical.rs", "equatorial_diameter_km"): ([P.wgccre2015()[b] for b in (10, 301, 199, 299, 499, 599, 699, 799, 899, 999)], "IAU WGCCRE 2015; the Sun's is IAU 2015 B3's", False),
        ("planetary.rs", "mean_elements_j2000"): ([x for n in BODIES for pair in t1[n] for x in pair] + [x for pair in P.jpl_table1_pluto() for x in pair], hip, False),
        ("refraction.rs", "refraction_bennett"): (oth["bennett"], keys + "16.3", False),
        ("refraction.rs", "refraction_saemundsson"): ([oth["saemundsson"][1], oth["saemundsson"][2], oth["saemundsson"][0]], keys + "16.4", False),
        ("riseset.rs", "DayContext::hour_angle_dec"): ([oth["rate"]], keys + "ch. 15", False),
        ("sun.rs", "equation_of_time"): ([sun["e"][0], sun["e"][1], "-1.25"], keys + "28.3, 25.4", False),
        ("sun.rs", "mean_longitude_meeus"): (down(sun["L0"]), keys + "25.2", False),
        ("sun.rs", "mean_anomaly_meeus"): (down(sun["M"]), keys + "25.3", False),
        ("sun.rs", "equation_of_center_meeus"): ([sun["C"][2], sun["C"][1], sun["C"][0], "-" + sun["C"][4], sun["C"][3], sun["C"][6]], keys + "ch. 25", False),
        ("sun.rs", "solar_longitude_meeus"): ([*sun["node"], "-" + sun["apparent"][0], "-" + sun["apparent"][1]], keys + "ch. 25", False),
        ("sun.rs", "solar_distance_au_meeus"): ([*down(sun["e"]), sun["a"]], keys + "25.4, 25.5", False),
        ("top2013/mod.rs", "top2013_to_icrs_matrix"): (P.top2013_rotation(), "TOP2013's README", False),
        ("zodiac.rs", "lahiri_ayanamsa"): (down(oth["p"]), keys + "21.6", False),
        # the book has −0.0001536; Keys's transcription −0.0001535, ERFA's moon98 and PyMeeus the former
        ("moon.rs", "sun_mean_anomaly"): (["24490000", "-0.0001536", *down(moon["M"][:2])], keys + "47.3", True),
    }
    return out


# 1.1.0's number is not its source's. (file, fn): [(id, 1.1.0's texts in order, the port's, why)]. The texts stand where Rust has them.
def changes():
    g, oth = P.erfa_gmst82(), P.meeus_others()
    day = lambda x: Decimal(x) / 240  # noqa: E731 — seconds of time to degrees
    return {
        ("calendar.rs", "gmst_degrees"): [("C1", ["280.46061837", "360.98564736629", "38710000", "0.000387933"],
                                           [day(g[0]) + 180, 360 + day(g[1]) / 36525, 1 / -day(g[3]), day(g[2])],
                                           "Meeus 12.4 rounds the IAU 1982 definition, which is in seconds of time")],
        ("nutation.rs", "precession_equatorial_meeus"): [("C2", ["0.6406161", "0.0000839", "0.0000050", "0.6406161", "0.0003041", "0.0000051", "0.5567530", "-0.0001185", "-0.0000116"],
                                                          [Decimal(x) / 3600 for x in (*oth["zeta"], *oth["z"], *oth["theta"])], "Meeus 21.3 is in arcseconds; 1.1.0 has it in degrees, to seven places")],
        ("parallax.rs", "Observer::geocentric_params"): [("C3", ["0.99664719", "0.99664719"], [1 - 1 / Decimal(P.erfa_frames()["f"])] * 2,
                                                          "b/a cut to eight digits, beside WGS-84's radius: WGS-84's own")],
        ("physical.rs", "apparent_diameter"): [("F4", ["206265", "206265", "206265"], [Decimal("206264.80624709635516")] * 3, "the arcseconds in a radian, rounded; and the small-angle form")],
        ("frames.rs", "vsop87d_to_iau2006"): [("C4", ["-0.00008564", "0.0056952", "0.300405"], None, "the difference of two precessions stops at t³; the IAU 2006 one goes on to t⁵")],
    }


# Named constants: (file, name): (the source's value, the source, or None and a reason for a guard, and the change's id if 1.1.0's differs).
def named():
    f, la, e, oth = P.erfa_frames(), P.lahiri(), P.meeus_eclipse(), P.meeus_others()
    au, c = Decimal(P.iau2012_b2()), Decimal(f["c"])
    au_km = au / 1000
    root = lambda x: Decimal(x).sqrt()  # noqa: E731
    return {
        ("aberration.rs", "C_AU_DAY"): (c * 86400 / au, "c · 86400 / au, both exact", "F6"),
        ("aberration.rs", "ABERRATION_CONSTANT"): (P.meeus_sun()["kappa"], "Meeus, ch. 23", None),
        ("aberration.rs", "SUN_SCHWARZSCHILD_AU"): (f["srs"], "ERFA SRS", None),
        ("apparent.rs", "moon_light_time_corrected.MEAN_MOTION"): (None, "the Moon's mean motion, for a correction of at most 0.09 s", None),
        ("apparent.rs", "moon_light_time_corrected.MEAN_TAU"): (Decimal(384400) / (c / 1000) / 86400, "384 400 km / c", None),
        ("calendar.rs", "J2000_0"): ("2451545", "by definition", None), ("calendar.rs", "JD_UNIX_EPOCH"): ("2440587.5", "by definition", None),
        ("calendar.rs", "DAYS_PER_JULIAN_CENTURY"): ("36525", "by definition", None), ("calendar.rs", "GREGORIAN_REFORM_JDN"): ("2299161", "1582-10-15", None),
        ("calendar.rs", "MAX_JDN"): (None, "a clamp", None), ("calendar.rs", "GREGORIAN_CYCLES"): (None, "a shift", None), ("calendar.rs", "JULIAN_CYCLES"): (None, "a shift", None),
        ("delta_t.rs", "LONG_TERM_JOIN"): ("2150", "Espenak & Meeus: the parabola from 2150", None),
        ("eclipse.rs", "EARTH_RADIUS_KM"): (oth["radius"], "Meeus, ch. 11", None), ("eclipse.rs", "SYNODIC_MONTH"): (e["jde"][0], "Meeus 49.1", None),
        ("eclipse.rs", "LUNATION_EPOCH"): (e["jde0"], "Meeus 49.1", None), ("eclipse.rs", "MAX_SEARCH_LUNATIONS"): (None, "a search window", None),
        ("elp2000/mod.rs", "AU_KM"): (au_km, "IAU 2012 B2", None), ("elp2000/mod.rs", "ARCSEC_PER_RAD"): (Decimal("206264.80624709635516"), "mathematics", None),
        ("elp2000/mod.rs", "DISTANCE_SCALE"): (Decimal("384747.9613701725") / Decimal("384747.980674318"), "ELPMPP02.for", None),
        ("frames.rs", "AS2R"): (Decimal("4.848136811095359935899141e-6"), "mathematics", None), ("nutation.rs", "AS2R"): (Decimal("4.848136811095359935899141e-6"), "mathematics", None),
        ("jpl/mod.rs", "AU_KM"): (au_km, "IAU 2012 B2", None), ("jpl/mod.rs", "C_KM_S"): (c / 1000, "exact", None), ("jpl/mod.rs", "SECONDS_PER_DAY"): ("86400", "by definition", None),
        ("nutation.rs", "DPPLAN_MAS"): (P.erfa_arguments()["b_offsets"][0], "ERFA nut00b", None), ("nutation.rs", "DEPLAN_MAS"): (P.erfa_arguments()["b_offsets"][1], "ERFA nut00b", None),
        ("nutation.rs", "TURNAS"): ("1296000", "360 · 3600", None), ("nutation.rs", "U01MUAS_TO_AS"): ("1e-7", "units", None), ("nutation.rs", "MAS_TO_AS"): ("1e-3", "units", None),
        ("nutation/iau2000a.rs", "U01MUAS_TO_AS"): ("1e-7", "units", None),
        ("parallax.rs", "EARTH_RADIUS_KM"): ("6378.137", "WGS-84", None),
        ("phase.rs", "SYNODIC_MONTH"): (None, "the mean lunation, for steps and for a count", None), ("phase.rs", "QUARTER_SYNODIC"): (None, "a quarter of it", None),
        ("phase.rs", "LUNATION_953_EPOCH"): (e["jde0"], "Meeus 49.1", None),
        ("physical.rs", "AU_KM"): (au_km, "IAU 2012 B2", None),
        ("refraction.rs", "BENNETT_MIN_ALT"): (root(oth["bennett"][0]) - Decimal(oth["bennett"][1]), "√7.31 − 4.4: where Bennett's formula turns", "C5"),
        ("refraction.rs", "SAEMUNDSSON_MIN_ALT"): (root(oth["saemundsson"][1]) - Decimal(oth["saemundsson"][2]), "√10.3 − 5.11", "C5"),
        ("refraction.rs", "STANDARD_PRESSURE_MBAR"): (oth["pressure"], "Meeus, ch. 16", None),
        ("riseset.rs", "REFRACTION_CORRECTION"): (Decimal(oth["stellar"]) / 60, "−34′, Meeus ch. 15", "C6"), ("riseset.rs", "SUN_RISE_SET_ALTITUDE"): (Decimal(oth["solar"]) / 60, "−50′, Meeus ch. 15", "C6"),
        ("riseset.rs", "MOON_RISE_SET_ALTITUDE"): (oth["lunar"], "Meeus, ch. 15: the mean", "S2"), ("riseset.rs", "M_TOL"): (None, "a tolerance", None),
        ("riseset.rs", "NEWTON_ITERS"): (None, "a cap", None), ("riseset.rs", "SCAN_STEPS"): (None, "a step", None),
        ("phenomena.rs", "BISECT_TOL"): (None, "a tolerance", None), ("phenomena.rs", "BISECT_ITERS"): (None, "a cap", None), ("phenomena.rs", "MAX_SEARCH_STEPS"): (None, "a cap", None),
        ("top2013/mod.rs", "MAX_POWER"): ("12", "TOP2013's README", None), ("top2013/mod.rs", "MAX_ARG"): (None, "the table's reach", None),
        ("top2013/mod.rs", "MU"): (None, "theories.py", None), ("top2013/mod.rs", "DAYS_PER_MILLENNIUM"): ("365250", "by definition", None),
        ("zodiac.rs", "LAHIRI_T0_JD"): (la[0], "Swiss Ephemeris, SE_SIDM_LAHIRI", None), ("zodiac.rs", "LAHIRI_MEAN_AT_T0"): (Decimal(la[1]) - Decimal(la[2]), "Swiss Ephemeris, SE_SIDM_LAHIRI", None),
        **{("jpl/mod.rs", n): (None, "NAIF's numbers and a cap: M7", None) for n in ("SOLAR_SYSTEM_BARYCENTER", "EARTH_MOON_BARYCENTER", "EARTH", "SUN", "J2000_FRAME", "MAX_CHAIN")},
        **{("jpl/daf.rs", n): (None, "the DAF format: M7", None) for n in ("RECORD_BYTES", "RECORD_WORDS", "FTP_VALIDATION", "FTP_OFFSET", "MAX_RECORD_WORDS", "read_index.SUMMARY_WORDS",
                                                                            "read_index.MAX_SUMMARIES")},
    }


# (file, fn): (the numbers no source has, in any order, and what they are).
GUARDS = {
    ("aberration.rs", "annual_aberration"): (["1e-10", "1e-10"], "a guard at the ecliptic's poles"),
    ("apparent.rs", "planet_aberrated"): (["1e-6"], "the light-time's tolerance, in days"),
    ("apparent.rs", "moon_light_time_corrected"): (["384400", "299792.458", "13.176358", "149597870.7"], "the mean distance, c, the mean motion and the au"),
    ("aspect.rs", "AspectKind::angle"): (["120"], "the aspects' angles"), ("aspect.rs", "AspectKind::default_orb"): (["8", "8", "6"], "conventional orbs"),
    ("calendar.rs", "jd_to_unix"): (["1e-3"], "the snap to a whole second"),
    ("coords.rs", "jd_to_decimal_year"): ([], ""),
    ("delta_t.rs", "predicted_delta_t"): (["-1820"], "the parabola's origin"), ("delta_t.rs", "jd_to_decimal_year"): (["2000", "-2451545", "365.25"], "by definition"),
    ("eclipse.rs", "eclipses_in_year"): (["20", "20"], "a step past an eclipse"),
    ("event.rs", "next_season"): (["-20", "20", "1e-8"], "a bracket and a tolerance"),
    ("event.rs", "mean_motion"): (["13.176358", "4.092339", "1.602131", "0.985609", "0.524033", "0.083091", "0.033460", "0.011733", "0.005981", "0.003972"], "mean motions, for a search window"),
    ("event.rs", "synodic_search_span"): (["40", "1.15", "800", "20000", "5"], "search windows"), ("event.rs", "find_synodic_event"): (["1e-8"], "a tolerance"),
    ("house.rs", "placidus_cusp"): (["1e-12"], "a tolerance"), ("jpl/mod.rs", "SpkFile::apparent_position"): (["1e-7"], "a tolerance, in seconds"),
    ("jpl/mod.rs", "tdb_minus_tt"): (["357.53", "0.98560028", "0.001657", "0.000014"], "the Astronomical Almanac's two-term TDB − TT, measured by P7"),
    ("moon.rs", "lunar_position"): (["149597870.7"], "the au"), ("parallax.rs", "horizontal_parallax_au"): (["149597870.7"], "the au"),
    ("nutation.rs", "frame_bias"): (["-0.0146", "-0.016617", "-0.0068192"], "the IERS Conventions' rounded offsets; frame_bias_matrix has the exact form"),
    ("phase.rs", "next_phase"): (["1e-8", "5"], "a tolerance and a check"),
    ("phenomena.rs", "golden_section_max"): (["0.618033988749895"], "the golden section: the step, not the answer"),
    ("phenomena.rs", "next_station"): (["5"], "a step"), ("phenomena.rs", "next_opposition"): (["5"], "a step"), ("phenomena.rs", "next_conjunction"): (["5"], "a step"),
    ("planetary.rs", "solve_kepler"): (["1e-15", "1e-12"], "tolerances"),
    ("refraction.rs", "refraction_with_conditions"): (["-273", "283", "273"], "Meeus, ch. 16, in its text: the factor for pressure and temperature"),
    ("riseset.rs", "DayContext::crossing"): (["1e-12", "1e-6"], "tolerances"),
    ("star.rs", "Star::position_at"): (["365.25", "1e-12"], "the Julian year, and a guard at the pole"),
    ("sun.rs", "equation_of_time"): ([], ""),
    ("top2013/mod.rs", "ellxyz"): (["-0.125", "0.375", "1e-15"], "Kepler's equation: a starting value and TOP2013.f's tolerance"),
    ("transit.rs", "station_threshold"): (["0.10", "0.06", "0.04", "0.012", "0.007", "0.003", "0.002"], "conventions: how slow is stationary"),
    ("transit.rs", "daily_motion"): (["0.1"], "a step"), ("transit.rs", "motion_state"): (["-5"], "a step"),
    ("transit.rs", "next_ingress"): (["0.25", "5", "40", "800", "1200", "3000", "5", "4500", "5", "6500", "5", "12500", "1e-8"], "search windows"),
    ("transit.rs", "next_retrograde_station"): (["5", "1e-6"], "a step and a tolerance"),
    ("eclipse.rs", "syzygy"): ([], ""), ("zodiac.rs", "lahiri_ayanamsa"): ([], ""),
}


def value(x):
    return x if isinstance(x, Decimal) else Decimal(x)


def check(literals=None):
    """The problems, and how many literals each kind accounts for."""
    problems, count = [], {"of a source": 0, "changed": 0, "guards": 0, "of form": 0}
    src, chg, used = sources_of(), changes(), set()
    for file in R.FILES:
        if file == "orbital.rs":
            continue
        lits = (literals or {}).get(file) or R.signed_literals(file)
        for fn, texts in lits.items():
            key = file, fn
            want, _, unsigned = src.get(key, ([], "", False))
            queue = [value(x) for x in want if abs(value(x)) not in FORM]
            changed = [value(x) for c in chg.get(key, []) for x in c[1]]
            guard = [value(x) for x in GUARDS.get(key, ([], ""))[0]]
            used.add(key)
            for t in texts:
                v = value(t)
                if abs(v) in FORM:
                    count["of form"] += 1
                elif changed and abs(v) == abs(changed[0]):
                    changed.pop(0)
                    count["changed"] += 1
                elif queue and (v == queue[0] or unsigned and abs(v) == abs(queue[0])):
                    queue.pop(0)
                    count["of a source"] += 1
                elif v in guard:
                    guard.remove(v)
                    count["guards"] += 1
                else:
                    problems.append(f"{file} {fn}: {t} is no number of its source" + (f", which has {queue[0]} here" if queue else ""))
                    queue = queue[1:]
            problems += [f"{file} {fn}: {what} {x} is not in 1.1.0" for what, xs in (("the source's", queue), ("the changed", changed), ("the guard", guard)) for x in xs]
    problems += [f"{f} {fn}: listed, and 1.1.0 has no such function with numbers" for f, fn in {*src, *chg, *(k for k, g in GUARDS.items() if g[0])} - used]
    for (file, fn), rows in chg.items():
        for cid, old, new, _ in rows:
            if new is not None and all(M.bits(M.from_decimal(o)) == M.bits(float(abs(n))) for o, n in zip(old, new)):
                problems.append(f"{file} {fn}: {cid} changes nothing")
    table, seen = named(), set()
    for file in R.FILES:
        if file == "orbital.rs":
            continue
        for owner, name, _, _, v, _ in R.consts(file):
            key = file, f"{owner}.{name}" if owner else name
            if isinstance(v, (list, tuple)) or v is None:
                continue
            if key not in table:
                problems.append(f"{file} {key[1]} = {v!r}: no source and no reason")
                continue
            seen.add(key)
            exact, _, cid = table[key]
            if exact is None:
                count["guards"] += 1
                continue
            same = abs(Decimal(v) - value(exact)) <= 2 * Decimal(math.ulp(float(v))) if isinstance(v, float) else v == int(exact)
            count["of a source" if same else "changed"] += 1
            if same == bool(cid) and cid != "S2":
                problems.append(f"{file} {key[1]} = {v!r}: " + (f"{cid} changes nothing" if same else f"not its source's {exact}"))
    problems += [f"{f} {n}: listed, and 1.1.0 has no such constant" for f, n in table.keys() - seen]
    problems += tables()
    return problems, count


def tables():
    """The Moon's two tables of chapter 47 against two transcriptions, and the Earth's elements against JPL's."""
    out = []
    go, er = P.meeus_moon_go(), P.erfa_moon98()
    for name, key in (("LONGITUDE_DISTANCE_TERMS", "lr"), ("LATITUDE_TERMS", "b")):
        mine = next(v for _, n, _, _, v, _ in R.consts("moon.rs") if n == name)
        mine = {tuple(r[:4]): tuple(map(str, r[4:])) if key == "lr" else str(r[4]) for r in mine}
        for who, t in (("Keys", go[key]), ("ERFA", er[key])):
            zero = ("0", "0") if key == "lr" else "0"
            bad = [k for k in mine.keys() | t.keys() if mine.get(k, zero) != t.get(k, zero)]
            if bad:
                out.append(f"moon.rs {name}: differs from {who}'s at {bad[:3]}")
    earth = next(v for _, n, _, _, v, _ in R.consts("planetary.rs") if n == "EARTH_ELEMENTS")
    if [x for pair in earth for x in pair] != [float(x) for pair in P.jpl_table1()["EM Bary"] for x in pair]:
        out.append("planetary.rs EARTH_ELEMENTS: not JPL's")
    return out


# ── the stars ───────────────────────────────────────────────────────────────────────────────────────────────────────

def stars():
    """[(name, HIP, ΔRA cos δ and ΔDec in arcsec, Δpm in mas a year, 1.1.0's magnitude, V)] against the new reduction, carried to J2000.0."""
    cat = {}
    for h, (ra, dec, pra, pdec, v) in P.hipparcos().items():
        ra, dec, pra, pdec = map(float, (ra, dec, pra, pdec))
        d = dec + 8.75 * pdec / 3.6e6
        cat[h] = (ra + 8.75 * pra / 3.6e6 / math.cos(math.radians(dec))) % 360, d, pra, pdec, v
    out = []
    for name, _, ra, dec, pra, pdec, mag in next(v for _, n, _, _, v, _ in R.consts("star.rs") if n == "NAVIGATIONAL_STARS"):
        c = math.cos(math.radians(dec))
        near = lambda h: math.hypot(((cat[h][0] - ra + 180) % 360 - 180) * c, cat[h][1] - dec)  # noqa: E731, B023
        h = min(cat, key=lambda h: near(h) + (0.02 * abs((cat[h][4] if cat[h][4] is not None else 9.0) - mag)))
        s = cat[h]
        out.append((name, h, ((s[0] - ra + 180) % 360 - 180) * c * 3600, (s[1] - dec) * 3600, s[2] - pra * 1000, s[3] - pdec * 1000, mag, s[4]))
    return out


def port_stars():
    """The port's table (A3): names, Bayer letters and magnitudes of 1.1.0, places and motions of the new Hipparcos reduction. Each place is moved
    along a straight line from J1991.25 to J2000.0 and given to 1e-7 degree, each motion to 1e-5″ a year."""
    old = {v[0]: v for v in next(v for _, n, _, _, v, _ in R.consts("star.rs") if n == "NAVIGATIONAL_STARS")}
    cat, out = P.hipparcos(), []
    for name, h, *_ in stars():
        ra, dec, pra, pdec = (float(x) for x in cat[h][:4])
        a, d, years = math.radians(ra), math.radians(dec), 8.75
        east, north = (-math.sin(a), math.cos(a), 0.0), (-math.sin(d) * math.cos(a), -math.sin(d) * math.sin(a), math.cos(d))
        mas = math.pi / 648000000
        v = [x + years * mas * (pra * e + pdec * n) for x, e, n in zip((math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)), east, north)]
        out.append((name, old[name][1], round(math.degrees(math.atan2(v[1], v[0])) % 360, 7), round(math.degrees(math.atan2(v[2], math.hypot(v[0], v[1]))), 7),
                    round(pra / 1000, 5), round(pdec / 1000, 5), old[name][6]))
    return out


def self_test():
    """Every literal a source accounts for, with its last digit changed, one at a time."""
    src, missed, tried = sources_of(), [], 0
    for file in R.FILES:
        lits = R.signed_literals(file)
        for (f, fn), (want, _, _) in src.items():
            if f != file:
                continue
            for k, t in enumerate(lits[fn]):
                if abs(value(t)) in FORM:
                    continue
                digit = t[-1] if "e" not in t else t.split("e")[0][-1]
                body, exp = (t, "") if "e" not in t else (t.split("e")[0], "e" + t.split("e")[1])
                bent = body[:-1] + ("1" if digit == "0" else str((int(digit) + 1) % 10 or 1)) + exp
                if value(bent) == value(t) or abs(value(bent)) in FORM:
                    continue
                tried += 1
                got, _ = check({file: {**lits, fn: [*lits[fn][:k], bent, *lits[fn][k + 1:]]}})
                if not got:
                    missed.append(f"{file} {fn} {t} as {bent}")
    print(f"constants --self-test: {tried} digits changed, {len(missed)} missed" + "".join(f"\n  {m}" for m in missed[:10]))
    return 1 if missed or tried < 300 else 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if argv[1:2] == ["--stars"]:
        rows = stars()
        for n, h, dra, ddec, pa, pd, mag, v in rows:
            print(f"  {n:16} HIP {h:6}  ΔRA·cosδ {dra:+9.2f}″  ΔDec {ddec:+9.2f}″  Δμ {pa:+8.2f} {pd:+8.2f} mas/yr  mag {mag:5.2f} V {v}")
        return 0
    if argv[1:2] not in (["--check"], ["--list"]):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    problems, count = check()
    if argv[1] == "--list":
        for (file, fn), rows in changes().items():
            for cid, old, new, why in rows:
                print(f"| {cid} | `{file[:-3]}::{fn}` | {', '.join(old)} | {', '.join(f'{x:.17g}' for x in new) if new else '—'} | {why} |")
        for (file, name), (exact, how, cid) in named().items():
            if cid:
                print(f"| {cid} | `{file[:-3]}::{name}` | | {float(value(exact))!r} | {how} |")
        print()
        for (file, fn), (xs, why) in GUARDS.items():
            if xs:
                print(f"- `{file[:-3]}::{fn}`: {', '.join(xs)} — {why}")
        return 0
    for p in problems:
        print("  " + p)
    print("constants --check: " + ", ".join(f"{n} {k}" for k, n in count.items()) + f"; {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
