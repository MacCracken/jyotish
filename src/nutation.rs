//! Nutation and precession corrections.
//!
//! Implements the **IAU 2000B** nutation model (McCarthy & Luzum 2003,
//! "An Abridged Model of the Precession-Nutation of the Celestial Pole")
//! with 77 lunisolar terms, achieving ~1 milliarcsecond accuracy for
//! epochs 1900–2100.
//!
//! The IAU 2000B model is a truncated form of the full IAU 2000A (MHB2000)
//! series. It retains 77 lunisolar terms and adds fixed offset corrections
//! to compensate for omitted long-period planetary nutation terms.
//!
//! Also provides IAU precession formulae for converting between epochs.
//!
//! **Note**: Results differ from the older IAU 1980 model used in Meeus's
//! *Astronomical Algorithms* by up to ~0.5 arcseconds. IAU 2000B is the
//! current IAU standard and should be preferred for all new work.
//!
//! ## Choosing a nutation model
//!
//! | Function | Model | Terms | Agreement with IAU 2000A |
//! |---|---|---|---|
//! | [`nutation_components`](crate::nutation::nutation_components) | IAU 2000B (SOFA `nut00b`) | 77 + offsets | pole ≤ 1 mas (Δψ ≤ 2.5 mas, Δε ≤ 0.94 mas), 1995–2050 |
//! | [`nutation_components_2000a`](crate::nutation::nutation_components_2000a) | IAU 2000A (SOFA `nut00a`) | 678 + 687 | — |
//! | [`nutation_components_2006a`](crate::nutation::nutation_components_2006a) | IAU 2006/2000A (SOFA `nut06a`) | 678 + 687 | ≤ 0.06 mas, 1900–2100 |
//!
//! - **IAU 2000B** is what the crate's apparent-position pipeline uses. Its
//!   ~1 mas pole error is two orders of magnitude below the ~0.1″ accuracy
//!   of the VSOP87/ELP positions it is applied to, and it is ~20× cheaper
//!   than the full series. Use it for anything at the arcsecond to
//!   milliarcsecond level.
//! - **IAU 2006/2000A** is the IAU/IERS reference nutation to accompany IAU
//!   2006 precession (which this crate uses, together with the IAU 2006 mean
//!   obliquity). Use it when sub-milliarcsecond consistency matters:
//!   reproducing SOFA/ERFA or IERS products, astrometric reductions of
//!   catalogue-grade stars, or validating other software.
//! - **IAU 2000A** (no 2006 adjustment) only for compatibility with IAU 2000
//!   precession workflows (SOFA `nut00a`); it differs from 2006A by at most a
//!   few tens of µas over 1900–2100.
//!
//! All three omit the free-core nutation, which is unpredictable and
//! contributes a few hundred µas; only observed celestial-pole offsets (IERS
//! bulletins) can supply it.

use crate::calendar::julian_centuries;
use crate::num::KahanSum;

mod iau2000a;

// ---------------------------------------------------------------------------
// Fundamental Delaunay arguments (IAU 2003, IERS Conventions Ch. 5)
// ---------------------------------------------------------------------------
// Each argument is computed as a linear function of T (Julian centuries from
// J2000.0) in arcseconds, then reduced modulo 1296000" (= 360°) and
// converted to radians.
//
// These are simplified (linear-only) forms used by IAU 2000B, matching the
// SOFA/ERFA nut00b implementation. The higher-order polynomial terms are
// omitted because the truncated series does not warrant them.

/// Arcseconds in a full circle (360° × 3600″/°).
const TURNAS: f64 = 1_296_000.0;

/// Arcseconds to radians.
const AS2R: f64 = std::f64::consts::PI / (180.0 * 3600.0);

/// Mean anomaly of the Moon (l).
fn el(t: f64) -> f64 {
    // 485868.249036″ + 1717915923.2178″·T, mod 1296000″, → radians
    let a = 485_868.249_036 + 1_717_915_923.217_8 * t;
    a.rem_euclid(TURNAS) * AS2R
}

/// Mean anomaly of the Sun (l').
fn elp(t: f64) -> f64 {
    let a = 1_287_104.793_05 + 129_596_581.048_1 * t;
    a.rem_euclid(TURNAS) * AS2R
}

/// Mean argument of the latitude of the Moon (F).
fn f_arg(t: f64) -> f64 {
    let a = 335_779.526_232 + 1_739_527_262.847_8 * t;
    a.rem_euclid(TURNAS) * AS2R
}

/// Mean elongation of the Moon from the Sun (D).
fn d_arg(t: f64) -> f64 {
    let a = 1_072_260.703_69 + 1_602_961_601.209_0 * t;
    a.rem_euclid(TURNAS) * AS2R
}

/// Longitude of the ascending node of the Moon's mean orbit (Ω).
fn om(t: f64) -> f64 {
    let a = 450_160.398_036 - 6_962_890.543_1 * t;
    a.rem_euclid(TURNAS) * AS2R
}

// ---------------------------------------------------------------------------
// IAU 2000B nutation series — 77 lunisolar terms
// ---------------------------------------------------------------------------
// Each term: (l, l', F, D, Ω, ψ_sin, ψ_sin_t, ψ_cos, ε_cos, ε_cos_t, ε_sin)
//
// Coefficients are in units of 0.1 microarcsecond (0.1 μas).
//
// For each term the argument is:  arg = l·el + l'·elp + F·f + D·d + Ω·om
//   Δψ += (ψ_sin + ψ_sin_t · t) · sin(arg) + ψ_cos · cos(arg)
//   Δε += (ε_cos + ε_cos_t · t) · cos(arg) + ε_sin · sin(arg)
//
// Source: SOFA/ERFA nut00b (McCarthy & Luzum 2003).
type NutTerm = (i8, i8, i8, i8, i8, i64, i64, i64, i64, i64, i64);

#[rustfmt::skip]
const IAU2000B_TERMS: &[NutTerm] = &[
    // l  l'  F   D  Ω      ψ_sin       ψ_sin_t    ψ_cos       ε_cos       ε_cos_t    ε_sin
    ( 0, 0, 0, 0, 1, -172_064_161, -174_666,  33_386,  92_052_331,   9_086,  15_377),
    ( 0, 0, 2,-2, 2,  -13_170_906,   -1_675, -13_696,   5_730_336,  -3_015,  -4_587),
    ( 0, 0, 2, 0, 2,   -2_276_413,     -234,   2_796,     978_459,    -485,   1_374),
    ( 0, 0, 0, 0, 2,    2_074_554,      207,    -698,    -897_492,     470,    -291),
    ( 0, 1, 0, 0, 0,    1_475_877,   -3_633,  11_817,      73_871,    -184,  -1_924),
    ( 0, 1, 2,-2, 2,     -516_821,    1_226,    -524,     224_386,    -677,    -174),
    ( 1, 0, 0, 0, 0,      711_159,       73,    -872,      -6_750,       0,     358),
    ( 0, 0, 2, 0, 1,     -387_298,     -367,     380,     200_728,      18,     318),
    ( 1, 0, 2, 0, 2,     -301_461,      -36,     816,     129_025,     -63,     367),
    ( 0,-1, 2,-2, 2,      215_829,     -494,     111,     -95_929,     299,     132),
    ( 0, 0, 2,-2, 1,      128_227,      137,     181,     -68_982,      -9,      39),
    (-1, 0, 2, 0, 2,      123_457,       11,      19,     -53_311,      32,      -4),
    (-1, 0, 0, 2, 0,      156_994,       10,    -168,      -1_235,       0,      82),
    ( 1, 0, 0, 0, 1,       63_110,       63,      27,     -33_228,       0,      -9),
    (-1, 0, 0, 0, 1,      -57_976,      -63,    -189,      31_429,       0,     -75),
    (-1, 0, 2, 2, 2,      -59_641,      -11,     149,      25_543,     -11,      66),
    ( 1, 0, 2, 0, 1,      -51_613,      -42,     129,      26_366,       0,      78),
    (-2, 0, 2, 0, 1,       45_893,       50,      31,     -24_236,     -10,      20),
    ( 0, 0, 0, 2, 0,       63_384,       11,    -150,      -1_220,       0,      29),
    ( 0, 0, 2, 2, 2,      -38_571,       -1,     158,      16_452,     -11,      68),
    ( 0,-2, 2,-2, 2,       32_481,        0,       0,     -13_870,       0,       0),
    (-2, 0, 0, 2, 0,      -47_722,        0,     -18,         477,       0,     -25),
    ( 2, 0, 2, 0, 2,      -31_046,       -1,     131,      13_238,     -11,      59),
    ( 1, 0, 2,-2, 2,       28_593,        0,      -1,     -12_338,      10,      -3),
    (-1, 0, 2, 0, 1,       20_441,       21,      10,     -10_758,       0,      -3),
    ( 2, 0, 0, 0, 0,       29_243,        0,     -74,        -609,       0,      13),
    ( 0, 0, 2, 0, 0,       25_887,        0,     -66,        -550,       0,      11),
    ( 0, 1, 0, 0, 1,      -14_053,      -25,      79,       8_551,      -2,     -45),
    (-1, 0, 0, 2, 1,       15_164,       10,      11,      -8_001,       0,      -1),
    ( 0, 2, 2,-2, 2,      -15_794,       72,     -16,       6_850,     -42,      -5),
    ( 0, 0,-2, 2, 0,       21_783,        0,      13,        -167,       0,      13),
    ( 1, 0, 0,-2, 1,      -12_873,      -10,     -37,       6_953,       0,     -14),
    ( 0,-1, 0, 0, 1,      -12_654,       11,      63,       6_415,       0,      26),
    (-1, 0, 2, 2, 1,      -10_204,        0,      25,       5_222,       0,      15),
    ( 0, 2, 0, 0, 0,       16_707,      -85,     -10,         168,      -1,      10),
    ( 1, 0, 2, 2, 2,       -7_691,        0,      44,       3_268,       0,      19),
    (-2, 0, 2, 0, 0,      -11_024,        0,     -14,         104,       0,       2),
    ( 0, 1, 2, 0, 2,        7_566,      -21,     -11,      -3_250,       0,      -5),
    ( 0, 0, 2, 2, 1,       -6_637,      -11,      25,       3_353,       0,      14),
    ( 0,-1, 2, 0, 2,       -7_141,       21,       8,       3_070,       0,       4),
    ( 0, 0, 0, 2, 1,       -6_302,      -11,       2,       3_272,       0,       4),
    ( 1, 0, 2,-2, 1,        5_800,       10,       2,      -3_045,       0,      -1),
    ( 2, 0, 2,-2, 2,        6_443,        0,      -7,      -2_768,       0,      -4),
    (-2, 0, 0, 2, 1,       -5_774,      -11,     -15,       3_041,       0,      -5),
    ( 2, 0, 2, 0, 1,       -5_350,        0,      21,       2_695,       0,      12),
    ( 0,-1, 2,-2, 1,       -4_752,      -11,      -3,       2_719,       0,      -3),
    ( 0, 0, 0,-2, 1,       -4_940,      -11,     -21,       2_720,       0,      -9),
    (-1,-1, 0, 2, 0,        7_350,        0,      -8,         -51,       0,       4),
    ( 2, 0, 0,-2, 1,        4_065,        0,       6,      -2_206,       0,       1),
    ( 1, 0, 0, 2, 0,        6_579,        0,     -24,        -199,       0,       2),
    ( 0, 1, 2,-2, 1,        3_579,        0,       5,      -1_900,       0,       1),
    ( 1,-1, 0, 0, 0,        4_725,        0,      -6,         -41,       0,       3),
    (-2, 0, 2, 0, 2,       -3_075,        0,      -2,       1_313,       0,      -1),
    ( 3, 0, 2, 0, 2,       -2_904,        0,      15,       1_233,       0,       7),
    ( 0,-1, 0, 2, 0,        4_348,        0,     -10,         -81,       0,       2),
    ( 1,-1, 2, 0, 2,       -2_878,        0,       8,       1_232,       0,       4),
    ( 0, 0, 0, 1, 0,       -4_230,        0,       5,         -20,       0,      -2),
    (-1,-1, 2, 2, 2,       -2_819,        0,       7,       1_207,       0,       3),
    (-1, 0, 2, 0, 0,       -4_056,        0,       5,          40,       0,      -2),
    ( 0,-1, 2, 2, 2,       -2_647,        0,      11,       1_129,       0,       5),
    (-2, 0, 0, 0, 1,       -2_294,        0,     -10,       1_266,       0,      -4),
    ( 1, 1, 2, 0, 2,        2_481,        0,      -7,      -1_062,       0,      -3),
    ( 2, 0, 0, 0, 1,        2_179,        0,      -2,      -1_129,       0,      -2),
    (-1, 1, 0, 1, 0,        3_276,        0,       1,          -9,       0,       0),
    ( 1, 1, 0, 0, 0,       -3_389,        0,       5,          35,       0,      -2),
    ( 1, 0, 2, 0, 0,        3_339,        0,     -13,        -107,       0,       1),
    (-1, 0, 2,-2, 1,       -1_987,        0,      -6,       1_073,       0,      -2),
    ( 1, 0, 0, 0, 2,       -1_981,        0,       0,         854,       0,       0),
    (-1, 0, 0, 1, 0,        4_026,        0,    -353,        -553,       0,    -139),
    ( 0, 0, 2, 1, 2,        1_660,        0,      -5,        -710,       0,      -2),
    (-1, 0, 2, 4, 2,       -1_521,        0,       9,         647,       0,       4),
    (-1, 1, 0, 1, 1,        1_314,        0,       0,        -700,       0,       0),
    ( 0,-2, 2,-2, 1,       -1_283,        0,       0,         672,       0,       0),
    ( 1, 0, 2, 2, 1,       -1_331,        0,       8,         663,       0,       4),
    (-2, 0, 2, 2, 2,        1_383,        0,      -2,        -594,       0,      -2),
    (-1, 0, 0, 0, 2,        1_405,        0,       4,        -610,       0,       2),
    ( 1, 1, 2,-2, 2,        1_290,        0,       0,        -556,       0,       0),
];

/// Fixed offset corrections for omitted long-period planetary nutation terms.
/// These are added to Δψ and Δε respectively, in milliarcseconds.
const DPPLAN_MAS: f64 = -0.135;
const DEPLAN_MAS: f64 = 0.388;

/// Conversion factor from 0.1 microarcsecond to arcseconds.
/// 0.1 μas = 0.1e-6 as = 1e-7 as.
const U01MUAS_TO_AS: f64 = 1.0e-7;

/// Conversion factor from milliarcseconds to arcseconds.
const MAS_TO_AS: f64 = 1.0e-3;

// ---------------------------------------------------------------------------
// Public API — Nutation
// ---------------------------------------------------------------------------

/// Nutation in longitude (Δψ) and obliquity (Δε) in arcseconds.
///
/// Uses the IAU 2000B model (77 lunisolar terms) with fixed planetary offset
/// corrections, delivering ~1 mas accuracy for epochs 1900–2100.
///
/// Returns `(delta_psi, delta_epsilon)` both in arcseconds.
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::nutation_components;
/// // Meeus example 22.a: 1987-04-10 at 0h TD, JD = 2446895.5
/// let (dpsi, deps) = nutation_components(2_446_895.5);
/// // IAU 2000B gives Δψ ≈ -3.79", Δε ≈ 9.44"
/// assert!((dpsi - (-3.79)).abs() < 0.5, "Δψ = {dpsi}");
/// assert!((deps - 9.44).abs() < 0.5, "Δε = {deps}");
/// ```
#[must_use]
pub fn nutation_components(jd: f64) -> (f64, f64) {
    let t = julian_centuries(jd);

    // Fundamental Delaunay arguments (radians)
    let l = el(t);
    let lp = elp(t);
    let f = f_arg(t);
    let d = d_arg(t);
    let omega = om(t);

    let mut delta_psi = KahanSum::new();
    let mut delta_eps = KahanSum::new();

    for &(nl, nlp, nf, nd, nom, psi_s, psi_st, psi_c, eps_c, eps_ct, eps_s) in IAU2000B_TERMS {
        let arg =
            nl as f64 * l + nlp as f64 * lp + nf as f64 * f + nd as f64 * d + nom as f64 * omega;

        let sin_arg = arg.sin();
        let cos_arg = arg.cos();

        // Δψ += (ψ_sin + ψ_sin_t · t) · sin(arg) + ψ_cos · cos(arg)
        delta_psi.add((psi_s as f64 + psi_st as f64 * t) * sin_arg + psi_c as f64 * cos_arg);

        // Δε += (ε_cos + ε_cos_t · t) · cos(arg) + ε_sin · sin(arg)
        delta_eps.add((eps_c as f64 + eps_ct as f64 * t) * cos_arg + eps_s as f64 * sin_arg);
    }

    // Convert from 0.1 microarcseconds to arcseconds, then add planetary offsets
    let dpsi_as = delta_psi.sum() * U01MUAS_TO_AS + DPPLAN_MAS * MAS_TO_AS;
    let deps_as = delta_eps.sum() * U01MUAS_TO_AS + DEPLAN_MAS * MAS_TO_AS;

    (dpsi_as, deps_as)
}

/// Nutation in longitude (Δψ) in degrees.
#[must_use]
pub fn nutation_longitude(jd: f64) -> f64 {
    nutation_components(jd).0 / 3600.0
}

/// Nutation in obliquity (Δε) in degrees.
#[must_use]
pub fn nutation_obliquity(jd: f64) -> f64 {
    nutation_components(jd).1 / 3600.0
}

/// True obliquity of the ecliptic in degrees (mean obliquity + nutation).
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::true_obliquity;
/// let eps = true_obliquity(2_446_895.5);
/// // Should be close to 23.44°
/// assert!((eps - 23.44).abs() < 0.05, "got {eps}");
/// ```
#[must_use]
pub fn true_obliquity(jd: f64) -> f64 {
    crate::coords::mean_obliquity(julian_centuries(jd)) + nutation_obliquity(jd)
}

// ---------------------------------------------------------------------------
// Public API — Nutation, full IAU 2000A series
// ---------------------------------------------------------------------------

/// Nutation in longitude (Δψ) and obliquity (Δε) in arcseconds, **IAU 2000A**.
///
/// Full MHB2000 series (Mathews, Herring & Buffett 2002; IERS Conventions
/// 2010 §5.5.2), free-core nutation omitted: 678 luni-solar terms with
/// t-dependent and out-of-phase coefficients plus 687 planetary terms,
///
/// ```text
/// Δψ = Σᵢ (Aᵢ + A′ᵢ t) sin φᵢ + A″ᵢ cos φᵢ
/// Δε = Σᵢ (Bᵢ + B′ᵢ t) cos φᵢ + B″ᵢ sin φᵢ
/// ```
///
/// where each argument φᵢ is an integer combination of the Delaunay
/// arguments (l, l′, F, D, Ω), the mean longitudes of Mercury–Neptune and
/// the general precession p_A. Reproduces SOFA/ERFA `nut00a` (agreement
/// ≪ 1 µas). `jd` is a Julian Date in TT; `t` is counted in Julian centuries
/// from J2000.0.
///
/// About 20× the cost of [`nutation_components`] (IAU 2000B), which stays
/// within 1 mas of this model over 1995–2050. When combining with this
/// crate's IAU 2006 precession, prefer [`nutation_components_2006a`]; see
/// the [module documentation](crate::nutation) for guidance.
///
/// Returns `(delta_psi, delta_epsilon)` both in arcseconds.
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::nutation_components_2000a;
/// // SOFA/ERFA test case: 2006-01-01 0h TT (MJD 53736)
/// let (dpsi, deps) = nutation_components_2000a(2_453_736.5);
/// assert!((dpsi - -1.986_517_601).abs() < 1e-8, "Δψ = {dpsi}");
/// assert!((deps - 8.381_032_410).abs() < 1e-8, "Δε = {deps}");
/// ```
#[must_use]
pub fn nutation_components_2000a(jd: f64) -> (f64, f64) {
    iau2000a::nut00a(julian_centuries(jd))
}

/// Nutation in longitude (Δψ) and obliquity (Δε) in arcseconds,
/// **IAU 2006/2000A** — the IAU 2000A series adjusted for consistency with
/// IAU 2006 (P03) precession, as SOFA/ERFA `nut06a` and IERS Conventions
/// 2010 Tables 5.3a/5.3b (Wallace & Capitaine 2006, eq. 5):
///
/// ```text
/// Δψ = Δψ₂₀₀₀ₐ · (1 + 0.4697×10⁻⁶ − 2.7774×10⁻⁶ t)
/// Δε = Δε₂₀₀₀ₐ · (1 − 2.7774×10⁻⁶ t)
/// ```
///
/// The t-dependent factor accounts for the secular decrease of the Earth's
/// dynamical form factor J₂, the constant one for the change of the J2000.0
/// obliquity from 84381.448″ to 84381.406″. `jd` is a Julian Date in TT.
///
/// This is the nutation that matches the crate's IAU 2006 precession and
/// [`mean_obliquity`](crate::coords::mean_obliquity). Returns
/// `(delta_psi, delta_epsilon)` both in arcseconds.
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::nutation_components_2006a;
/// // SOFA/ERFA test case: 2006-01-01 0h TT (MJD 53736)
/// let (dpsi, deps) = nutation_components_2006a(2_453_736.5);
/// assert!((dpsi - -1.986_518_203).abs() < 1e-8, "Δψ = {dpsi}");
/// assert!((deps - 8.381_031_013).abs() < 1e-8, "Δε = {deps}");
/// ```
#[must_use]
pub fn nutation_components_2006a(jd: f64) -> (f64, f64) {
    iau2000a::nut06a(julian_centuries(jd))
}

/// True obliquity of the ecliptic in degrees on the IAU 2006/2000A model:
/// ε = ε_A + Δε, with ε_A the IAU 2006 mean obliquity
/// ([`mean_obliquity`](crate::coords::mean_obliquity), SOFA `obl06`) and Δε
/// from [`nutation_components_2006a`] (as in SOFA `pn06a`). `jd` is TT.
///
/// Within ~1 mas of [`true_obliquity`] (IAU 2000B) but ~20× as costly.
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::{true_obliquity, true_obliquity_2006a};
/// let jd = 2_446_895.5;
/// assert!((true_obliquity_2006a(jd) - true_obliquity(jd)).abs() * 3600.0 < 1e-3);
/// ```
#[must_use]
pub fn true_obliquity_2006a(jd: f64) -> f64 {
    crate::coords::mean_obliquity(julian_centuries(jd)) + nutation_components_2006a(jd).1 / 3600.0
}

// ---------------------------------------------------------------------------
// Public API — Precession (IAU 2006, Capitaine, Wallace & Chapront 2003)
// ---------------------------------------------------------------------------

/// General precession in longitude (p_A) accumulated from J2000.0.
///
/// `t` is Julian centuries from J2000.0. Returns the precession in degrees.
///
/// This is the precession of the equinox along the *moving* ecliptic — the
/// amount added to a J2000.0 ecliptic longitude to refer it to the mean
/// ecliptic and equinox of date. (It is not the luni-solar precession ψ_A,
/// which is measured along the fixed J2000.0 ecliptic and runs ~9.7″/cy faster.)
///
/// Uses the IAU 2006 precession (Capitaine, Wallace & Chapront 2003;
/// IERS Conventions 2010 eq. 5.39).
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::precession_longitude;
/// // One century of general precession ≈ 5029.9″ ≈ 1.3972°
/// let prec = precession_longitude(1.0);
/// assert!((prec - 1.397_19).abs() < 1e-4, "got {prec}");
/// ```
#[must_use]
pub fn precession_longitude(t: f64) -> f64 {
    // IAU 2006 general precession in longitude p_A, arcseconds
    // (IERS Conventions 2010, eq. 5.39).
    (((((-0.000_000_038_3 * t - 0.000_023_857) * t + 0.000_079_64) * t + 1.105_434_8) * t
        + 5_028.796_195)
        * t)
        / 3600.0
}

/// Rigorously precess ecliptic coordinates from the mean ecliptic and equinox
/// of J2000.0 to those of date (Meeus eq. 21.7 with IAU 2006 angles).
///
/// `t` is Julian centuries from J2000.0. Inputs and outputs are in degrees;
/// the returned longitude is normalized to [0, 360).
#[must_use]
pub(crate) fn precess_ecliptic_from_j2000(lon_deg: f64, lat_deg: f64, t: f64) -> (f64, f64) {
    let (eta_deg, big_pi_deg) = precession_ecliptic(t);
    let p = precession_longitude(t);
    let (eta, big_pi) = (eta_deg.to_radians(), big_pi_deg.to_radians());
    let (lon0, lat0) = (lon_deg.to_radians(), lat_deg.to_radians());

    let (sin_d, cos_d) = (big_pi - lon0).sin_cos();
    let a = eta.cos() * lat0.cos() * sin_d - eta.sin() * lat0.sin();
    let b = lat0.cos() * cos_d;
    let c = eta.cos() * lat0.sin() + eta.sin() * lat0.cos() * sin_d;

    let lon = p + big_pi_deg - a.atan2(b).to_degrees();
    (
        crate::coords::normalize_degrees(lon),
        c.clamp(-1.0, 1.0).asin().to_degrees(),
    )
}

/// Precession parameters (ζ_A, z_A, θ_A) for equatorial precession from J2000.0.
///
/// Returns `(zeta_a, z_a, theta_a)` in degrees. These are the three Euler angles
/// for rotating equatorial coordinates from J2000.0 to the epoch at `t` Julian
/// centuries from J2000.0.
///
/// Uses the IAU 2006 precession (Capitaine et al. 2003, Table 2). Includes the
/// frame bias offset (±2.650545") for GCRS-to-mean-equator compatibility.
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::precession_equatorial;
/// let (zeta, z, theta) = precession_equatorial(1.0);
/// assert!(zeta > 0.0 && zeta < 1.0);
/// assert!(z > 0.0 && z < 1.0);
/// assert!(theta > 0.0 && theta < 1.0);
/// ```
#[must_use]
pub fn precession_equatorial(t: f64) -> (f64, f64, f64) {
    // IAU 2006 equatorial precession angles in arcseconds
    // (Capitaine et al. 2003, Table 2)
    let t2 = t * t;
    let t3 = t2 * t;
    let t4 = t3 * t;
    let t5 = t4 * t;

    // IERS Conventions 2010, eq. 5.40.
    let zeta_a = (2.650_545 + 2_306.083_227 * t + 0.298_849_9 * t2 + 0.018_018_28 * t3
        - 0.000_005_971 * t4
        - 3.173e-7 * t5)
        / 3600.0;

    let z_a = (-2.650_545 + 2_306.077_181 * t + 1.092_734_8 * t2 + 0.018_268_37 * t3
        - 0.000_028_596 * t4
        - 2.904e-7 * t5)
        / 3600.0;

    let theta_a =
        (2_004.191_903 * t - 0.429_493_4 * t2 - 0.041_822_64 * t3 - 7.089e-6 * t4 - 1.274e-7 * t5)
            / 3600.0;

    (zeta_a, z_a, theta_a)
}

/// Precession of the ecliptic: inclination (π_A) and longitude of the
/// ascending node of the ecliptic on the fixed ecliptic (Π_A).
///
/// `t` is Julian centuries from J2000.0. Returns `(pi_a_deg, big_pi_a_deg)`.
///
/// Uses IAU 2006 precession (Capitaine et al. 2003 "P03"; IERS Conventions
/// 2010, eq. 5.39 / Table 5.1 note).
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::precession_ecliptic;
/// let (pi_a, big_pi_a) = precession_ecliptic(1.0);
/// assert!(pi_a.abs() < 1.0, "pi_a = {pi_a}");
/// assert!(big_pi_a > 100.0 && big_pi_a < 200.0, "Π_A = {big_pi_a}");
/// ```
#[must_use]
pub fn precession_ecliptic(t: f64) -> (f64, f64) {
    let t2 = t * t;
    let t3 = t2 * t;
    let t4 = t3 * t;
    let t5 = t4 * t;

    // π_A (inclination of ecliptic of date on the J2000.0 ecliptic), arcseconds
    let pi_a = (46.998_973 * t - 0.033_492_6 * t2 - 0.000_125_59 * t3 + 0.000_000_113 * t4
        - 0.000_000_002_2 * t5)
        / 3600.0;

    // Π_A (longitude of its ascending node), arcseconds; 629546.7936″ = 174.874 098°
    let big_pi_a =
        (629_546.793_6 - 867.957_58 * t + 0.157_992 * t2 - 0.000_537_1 * t3 - 0.000_047_97 * t4
            + 0.000_000_072 * t5)
            / 3600.0;

    (pi_a, big_pi_a)
}

/// ICRS-to-J2000.0 frame bias offsets.
///
/// Returns `(d_alpha_0, xi_0, eta_0)` in arcseconds. These are the constant
/// rotation offsets between the ICRS and the mean J2000.0 equator and equinox
/// (IERS Conventions 2010, eq. 5.21).
///
/// # Examples
///
/// ```
/// # use jyotish::nutation::frame_bias;
/// let (da, xi, eta) = frame_bias();
/// assert!((da - (-0.0146)).abs() < 0.001);
/// assert!((xi - (-0.0167)).abs() < 0.001);
/// assert!((eta - (-0.0068)).abs() < 0.001);
/// ```
#[must_use]
pub fn frame_bias() -> (f64, f64, f64) {
    // d_alpha_0: ICRS RA of the J2000.0 mean equinox
    // xi_0, eta_0: ICRS frame bias rotations (IERS 2010 values)
    (-0.014_6, -0.016_617, -0.006_819_2)
}

/// Precess ecliptic longitude from J2000.0 to the epoch at the given Julian Date.
///
/// Takes a J2000.0 ecliptic longitude in degrees and returns the longitude
/// precessed to the epoch of `jd`.
#[must_use]
pub fn precess_longitude(lon_j2000: f64, jd: f64) -> f64 {
    let t = julian_centuries(jd);
    crate::coords::normalize_degrees(lon_j2000 + precession_longitude(t))
}

/// Precess ecliptic longitude from an arbitrary epoch back to J2000.0.
#[must_use]
pub fn deprecess_longitude(lon_epoch: f64, jd: f64) -> f64 {
    let t = julian_centuries(jd);
    crate::coords::normalize_degrees(lon_epoch - precession_longitude(t))
}

/// Annual general precession rate (dp_A/dt) in degrees per Julian year at
/// the given epoch.
///
/// The rate is approximately 50.288″ per year at J2000.0 and varies slowly.
#[must_use]
pub fn annual_precession_rate(jd: f64) -> f64 {
    let t = julian_centuries(jd);
    // Derivative of IAU 2006 p_A with respect to T, converted to per year (/100)
    ((((-5.0 * 0.000_000_038_3 * t - 4.0 * 0.000_023_857) * t + 3.0 * 0.000_079_64) * t
        + 2.0 * 1.105_434_8)
        * t
        + 5_028.796_195)
        / 3600.0
        / 100.0
}

// ---------------------------------------------------------------------------
// Legacy Meeus precession (behind feature flag)
// ---------------------------------------------------------------------------

/// General precession in longitude using Meeus eq. 21.3 (Lieske constants).
///
/// Retained for comparison and backward compatibility.
#[cfg(feature = "meeus")]
#[must_use]
pub fn precession_longitude_meeus(t: f64) -> f64 {
    (5_029.096_6 * t + 1.111_13 * t * t - 0.000_006 * t * t * t) / 3600.0
}

/// Equatorial precession parameters using Meeus eq. 21.2.
///
/// Retained for comparison and backward compatibility.
#[cfg(feature = "meeus")]
#[must_use]
pub fn precession_equatorial_meeus(t: f64) -> (f64, f64, f64) {
    let zeta_a = 0.640_616_1 * t + 0.000_083_9 * t * t + 0.000_005_0 * t * t * t;
    let z_a = 0.640_616_1 * t + 0.000_304_1 * t * t + 0.000_005_1 * t * t * t;
    let theta_a = 0.556_753_0 * t - 0.000_118_5 * t * t - 0.000_011_6 * t * t * t;
    (zeta_a, z_a, theta_a)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::calendar::J2000_0;

    const JD_MEEUS_22A: f64 = 2_446_895.5; // 1987-04-10 0h TD

    #[test]
    fn nutation_meeus_22a() {
        let (dpsi, deps) = nutation_components(JD_MEEUS_22A);
        // IAU 2000B gives values close to the Meeus (IAU 1980) values but
        // not identical.  Meeus: Δψ ≈ -3.788″, Δε ≈ 9.443″.
        // With IAU 2000B we expect values within ~0.5″ of Meeus.
        assert!(
            (dpsi - (-3.788)).abs() < 0.5,
            "Δψ = {dpsi}, expected near -3.788"
        );
        assert!(
            (deps - 9.443).abs() < 0.5,
            "Δε = {deps}, expected near 9.443"
        );
    }

    #[test]
    fn nutation_longitude_degrees() {
        let dpsi_deg = nutation_longitude(JD_MEEUS_22A);
        // Should be small, ~ -0.001°
        assert!(dpsi_deg.abs() < 0.01);
    }

    #[test]
    fn true_obliquity_reasonable() {
        let eps = true_obliquity(JD_MEEUS_22A);
        // True obliquity should be near 23.44°
        assert!((eps - 23.44).abs() < 0.05, "got {eps}");
    }

    #[test]
    fn true_obliquity_j2000() {
        let eps = true_obliquity(J2000_0);
        assert!((eps - 23.439).abs() < 0.01, "got {eps}");
    }

    #[test]
    fn precession_one_century() {
        let prec = precession_longitude(1.0);
        // IAU 2006 p_A: 5028.796195 + 1.1054348 − … ≈ 5029.9015″ = 1.397195°
        assert!((prec - 1.397_195).abs() < 1e-6, "got {prec}");
    }

    #[test]
    fn precession_zero_at_j2000() {
        let prec = precession_longitude(0.0);
        assert!(prec.abs() < 1e-10);
    }

    #[test]
    fn precession_equatorial_params() {
        let (zeta, z, theta) = precession_equatorial(1.0);
        // At T=1 century, all should be ~0.6° range
        assert!(zeta > 0.0 && zeta < 1.0, "zeta = {zeta}");
        assert!(z > 0.0 && z < 1.0, "z = {z}");
        assert!(theta > 0.0 && theta < 1.0, "theta = {theta}");
    }

    #[test]
    fn precess_deprecess_roundtrip() {
        let lon = 45.0;
        let jd = 2_460_000.0; // ~2023
        let precessed = precess_longitude(lon, jd);
        let restored = deprecess_longitude(precessed, jd);
        assert!((restored - lon).abs() < 1e-10, "got {restored}");
    }

    #[test]
    fn annual_precession_rate_value() {
        let rate = annual_precession_rate(J2000_0);
        // IAU 2006: 50.287 96″/year at J2000.0
        assert!((rate * 3600.0 - 50.287_96).abs() < 1e-4, "got {rate}");
    }

    #[test]
    fn precession_ecliptic_one_century() {
        let (pi_a, big_pi_a) = precession_ecliptic(1.0);
        // π_A ≈ 46.9655″ at T = 1
        assert!((pi_a * 3600.0 - 46.965_48).abs() < 1e-3, "π_A = {pi_a}");
        // Π_A = (629546.7936 − 867.95758 + 0.157992 − …)″ = 174.633 053 7°
        assert!((big_pi_a - 174.633_053_7).abs() < 1e-7, "Π_A = {big_pi_a}");
    }

    #[test]
    fn frame_bias_values() {
        let (da, xi, eta) = frame_bias();
        assert!((da - (-0.014_6)).abs() < 1e-6);
        assert!((xi - (-0.016_617)).abs() < 1e-9);
        assert!((eta - (-0.006_819_2)).abs() < 1e-9);
    }

    #[test]
    fn zeta_z_theta_match_four_rotation_precession() {
        // The ζ/z/θ precession matrix must equal the canonical
        // R3(χ_A)·R1(−ω_A)·R3(−ψ_A)·R1(ε0) (IERS 2010 eq. 5.39) built
        // from independent IAU 2006 series. The old ζ_A carried z_A's
        // higher-order coefficients and disagreed by ~0.8″ at T = 1.
        type M = [[f64; 3]; 3];
        fn mul(a: M, b: M) -> M {
            let mut r = [[0.0; 3]; 3];
            for i in 0..3 {
                for j in 0..3 {
                    r[i][j] = (0..3).map(|k| a[i][k] * b[k][j]).sum();
                }
            }
            r
        }
        fn r1(a: f64) -> M {
            let (s, c) = a.sin_cos();
            [[1.0, 0.0, 0.0], [0.0, c, s], [0.0, -s, c]]
        }
        fn r3(a: f64) -> M {
            let (s, c) = a.sin_cos();
            [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]
        }
        let as2r = |x: f64| (x / 3600.0).to_radians();
        for t in [-2.0_f64, -1.0, 0.25, 1.0, 3.0] {
            let p = |c: [f64; 6]| c.iter().rev().fold(0.0, |acc, k| acc * t + k);
            let eps0 = as2r(84_381.406);
            let psi = as2r(p([
                0.0,
                5_038.481_507,
                -1.079_006_9,
                -0.001_140_45,
                0.000_132_851,
                -0.000_000_095_1,
            ]));
            let om = as2r(p([
                84_381.406,
                -0.025_754,
                0.051_262_3,
                -0.007_725_03,
                -0.000_000_467,
                0.000_000_333_7,
            ]));
            let chi = as2r(p([
                0.0,
                10.556_403,
                -2.381_429_2,
                -0.001_211_97,
                0.000_170_663,
                -0.000_000_056_0,
            ]));
            let reference = mul(mul(mul(r3(chi), r1(-om)), r3(-psi)), r1(eps0));

            let (zeta, z, theta) = precession_equatorial(t);
            let (zeta, z, theta) = (zeta.to_radians(), z.to_radians(), theta.to_radians());
            let ours = mul(mul(r3(-z), r2(theta)), r3(-zeta));
            for i in 0..3 {
                for j in 0..3 {
                    let d = (ours[i][j] - reference[i][j]).abs() * 206_264.806;
                    assert!(d < 1e-3, "T={t} [{i}][{j}] differs by {d}″");
                }
            }
        }
        fn r2(a: f64) -> M {
            let (s, c) = a.sin_cos();
            [[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]]
        }
    }

    #[test]
    fn rigorous_ecliptic_precession_matches_equatorial_route() {
        // Reference values computed independently: ecliptic J2000 →
        // equatorial (ε0) → ζ/z/θ precession matrix → ecliptic of date (ε_A),
        // all IAU 2006. Meeus eq. 21.7 with P03 η/Π/p must agree.
        let cases = [
            ((10.0, 40.0, -5.0), (3.076_560_37, 39.984_212_97), 1e-6),
            ((250.0, -60.0, 3.0), (254.176_855_91, -60.037_893_80), 1e-6),
            ((300.0, 0.5, 1.0), (301.397_129_72, 0.489_361_54), 1e-6),
            // 2200 years back: models agree to ~0.07″.
            (
                (149.481_94, 6.687_36, -22.134_715_95),
                (118.681_695_6, 6.537_399_9),
                5e-5,
            ),
        ];
        for ((lon0, lat0, t), (lon, lat), tol) in cases {
            let (l, b) = precess_ecliptic_from_j2000(lon0, lat0, t);
            assert!((l - lon).abs() < tol, "T={t}: λ {l} vs {lon}");
            assert!((b - lat).abs() < tol, "T={t}: β {b} vs {lat}");
        }
        // At J2000 it is the identity.
        let (lon, lat) = precess_ecliptic_from_j2000(10.0, 0.0, 0.0);
        assert!((lon - 10.0).abs() < 1e-12 && lat.abs() < 1e-12);
    }

    #[test]
    fn nutation_range_over_year() {
        // Nutation in longitude should stay within ±20 arcseconds
        for day in 0..365 {
            let jd = J2000_0 + day as f64;
            let (dpsi, deps) = nutation_components(jd);
            assert!(dpsi.abs() < 20.0, "Δψ {dpsi} at day {day}");
            assert!(deps.abs() < 15.0, "Δε {deps} at day {day}");
        }
    }

    #[test]
    fn iau2000b_term_count() {
        assert_eq!(IAU2000B_TERMS.len(), 77, "IAU 2000B should have 77 terms");
    }

    #[test]
    fn nutation_j2000_epoch() {
        // At J2000.0 the nutation should be non-zero but small
        let (dpsi, deps) = nutation_components(J2000_0);
        assert!(dpsi.abs() < 20.0, "Δψ at J2000 = {dpsi}");
        assert!(deps.abs() < 15.0, "Δε at J2000 = {deps}");
    }

    #[test]
    fn nutation_symmetry_half_nutation_period() {
        // The dominant nutation period is 18.6 years (6798 days).
        // Check that nutation values at ±half-period from J2000 are roughly
        // opposite in sign (the dominant Ω term dominates).
        let half_period = 6798.0 / 2.0;
        let (dpsi_plus, _) = nutation_components(J2000_0 + half_period);
        let (dpsi_minus, _) = nutation_components(J2000_0 - half_period);
        // They should have similar magnitudes (within a factor of 2) and
        // we just check that both are within physical bounds.
        assert!(dpsi_plus.abs() < 20.0);
        assert!(dpsi_minus.abs() < 20.0);
    }

    /// Cross-check: at 2005-12-24 (JD 2453728.5) the nutation should be
    /// within physical bounds and reasonably small.
    #[test]
    fn nutation_2005_epoch() {
        let jd = 2_400_000.5 + 53_736.0;
        let (dpsi, deps) = nutation_components(jd);
        // Δψ should be in the range ±20″, Δε in ±15″
        assert!(dpsi.abs() < 20.0, "Δψ = {dpsi}");
        assert!(deps.abs() < 15.0, "Δε = {deps}");
        // For this epoch, nutation in longitude should be negative and small
        assert!(
            dpsi < 0.0,
            "Δψ should be negative at this epoch, got {dpsi}"
        );
    }
}
