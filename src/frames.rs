//! Reference-frame ties: ICRS, FK5, the mean J2000.0 frame, and the mean
//! equator / ecliptic of date.
//!
//! - **Frame bias** — the fixed rotation from the ICRS to the mean equator
//!   and equinox of J2000.0 (IERS Conventions 2010, eq. 5.21).
//! - **Precession** — IAU 2006 (P03) rotation from the mean J2000.0 frame to
//!   the mean equator and equinox of date.
//! - **FK5 ↔ ICRS** — the FK5 catalogue frame's orientation relative to the
//!   ICRS/Hipparcos frame (Feissel & Mignard 1998, as in SOFA/ERFA `fk5hip`).
//! - **VSOP87 → FK5** — the small correction from the VSOP87 dynamical frame
//!   to FK5 (Meeus, *Astronomical Algorithms*, eq. 32.3).
//!
//! Rotation matrices follow the SOFA convention: they act on column vectors,
//! `v_new = M · v_old`, and `R1/R2/R3(φ)` rotate the *axes* by φ about x/y/z.
//!
//! Constants and test vectors are cross-checked against ERFA (the
//! BSD-licensed derivative of the IAU SOFA library) in the unit tests.

use crate::calendar::julian_centuries;
use crate::coords::{mean_obliquity, normalize_degrees};

/// A 3×3 rotation matrix acting on column vectors.
pub type Matrix3 = [[f64; 3]; 3];

/// Arcseconds to radians.
const AS2R: f64 = std::f64::consts::PI / (180.0 * 3600.0);

// ---------------------------------------------------------------------------
// Matrix helpers
// ---------------------------------------------------------------------------

/// Matrix product `a · b`.
#[must_use]
pub fn mat_mul(a: &Matrix3, b: &Matrix3) -> Matrix3 {
    let mut r = [[0.0; 3]; 3];
    for (i, row) in r.iter_mut().enumerate() {
        for (j, cell) in row.iter_mut().enumerate() {
            *cell = a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j];
        }
    }
    r
}

/// Matrix–vector product `m · v`.
#[must_use]
#[inline]
pub fn mat_vec(m: &Matrix3, v: [f64; 3]) -> [f64; 3] {
    [
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    ]
}

/// Transpose (the inverse of a rotation matrix).
#[must_use]
pub fn transpose(m: &Matrix3) -> Matrix3 {
    [
        [m[0][0], m[1][0], m[2][0]],
        [m[0][1], m[1][1], m[2][1]],
        [m[0][2], m[1][2], m[2][2]],
    ]
}

/// Rotation of the axes about x by `phi` radians.
fn r1(phi: f64) -> Matrix3 {
    let (s, c) = phi.sin_cos();
    [[1.0, 0.0, 0.0], [0.0, c, s], [0.0, -s, c]]
}

/// Rotation of the axes about y by `phi` radians.
fn r2(phi: f64) -> Matrix3 {
    let (s, c) = phi.sin_cos();
    [[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]]
}

/// Rotation of the axes about z by `phi` radians.
fn r3(phi: f64) -> Matrix3 {
    let (s, c) = phi.sin_cos();
    [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]
}

/// Rotation matrix from a rotation vector (axis × angle, radians), as SOFA
/// `rv2m`.
fn rotation_from_vector(w: [f64; 3]) -> Matrix3 {
    let phi = (w[0] * w[0] + w[1] * w[1] + w[2] * w[2]).sqrt();
    let (s, c) = phi.sin_cos();
    let f = 1.0 - c;
    let (x, y, z) = if phi > 0.0 {
        (w[0] / phi, w[1] / phi, w[2] / phi)
    } else {
        (w[0], w[1], w[2])
    };
    [
        [x * x * f + c, x * y * f + z * s, x * z * f - y * s],
        [y * x * f - z * s, y * y * f + c, y * z * f + x * s],
        [z * x * f + y * s, z * y * f - x * s, z * z * f + c],
    ]
}

// ---------------------------------------------------------------------------
// Spherical ↔ Cartesian
// ---------------------------------------------------------------------------

/// Unit-free Cartesian vector from spherical coordinates (degrees, any
/// distance unit).
#[must_use]
#[inline]
pub fn to_cartesian(lon_deg: f64, lat_deg: f64, r: f64) -> [f64; 3] {
    let (sl, cl) = lon_deg.to_radians().sin_cos();
    let (sb, cb) = lat_deg.to_radians().sin_cos();
    [r * cb * cl, r * cb * sl, r * sb]
}

/// Spherical `(lon_deg ∈ [0, 360), lat_deg, r)` from a Cartesian vector.
#[must_use]
#[inline]
pub fn to_spherical(v: [f64; 3]) -> (f64, f64, f64) {
    let rxy = (v[0] * v[0] + v[1] * v[1]).sqrt();
    let r = (rxy * rxy + v[2] * v[2]).sqrt();
    (
        normalize_degrees(v[1].atan2(v[0]).to_degrees()),
        v[2].atan2(rxy).to_degrees(),
        r,
    )
}

// ---------------------------------------------------------------------------
// ICRS → mean J2000.0 → mean of date
// ---------------------------------------------------------------------------

/// Frame-bias matrix: ICRS → mean equator and equinox of J2000.0.
///
/// `B = R1(−η0) · R2(ξ0) · R3(dα0)` with dα0 = −0.0146″ (ICRS RA of the
/// J2000.0 equinox), ξ0 = −0.041775″ · sin ε0 and η0 = −0.0068192″
/// (IERS Conventions 2010, eq. 5.21; SOFA `bi00`).
#[must_use]
pub fn frame_bias_matrix() -> Matrix3 {
    let eps0 = 84_381.448 * AS2R;
    let dpsi_bias = -0.041_775 * AS2R;
    let deps_bias = -0.006_819_2 * AS2R;
    let dra0 = -0.014_6 * AS2R;
    mat_mul(
        &mat_mul(&r1(-deps_bias), &r2(dpsi_bias * eps0.sin())),
        &r3(dra0),
    )
}

/// IAU 2006 precession matrix: mean equator and equinox of J2000.0 → mean
/// equator and equinox of date, `P = R3(−z_A) · R2(θ_A) · R3(−ζ_A)`.
///
/// `jd_tt` is a Julian Date in TT.
#[must_use]
pub fn precession_matrix(jd_tt: f64) -> Matrix3 {
    let (zeta, z, theta) = crate::nutation::precession_equatorial(julian_centuries(jd_tt));
    mat_mul(
        &mat_mul(&r3(-z.to_radians()), &r2(theta.to_radians())),
        &r3(-zeta.to_radians()),
    )
}

/// Bias-precession matrix: ICRS → mean equator and equinox of date (`P · B`).
#[must_use]
pub fn icrs_to_mean_equator_matrix(jd_tt: f64) -> Matrix3 {
    mat_mul(&precession_matrix(jd_tt), &frame_bias_matrix())
}

/// Rotation from equatorial to ecliptic coordinates for obliquity `eps_deg`.
#[must_use]
pub fn equator_to_ecliptic_matrix(eps_deg: f64) -> Matrix3 {
    r1(eps_deg.to_radians())
}

/// ICRS → mean ecliptic and equinox of date: `R1(ε_A) · P · B`.
#[must_use]
pub fn icrs_to_mean_ecliptic_matrix(jd_tt: f64) -> Matrix3 {
    mat_mul(
        &equator_to_ecliptic_matrix(mean_obliquity(julian_centuries(jd_tt))),
        &icrs_to_mean_equator_matrix(jd_tt),
    )
}

/// Rotate an ICRS vector to the mean ecliptic and equinox of date and return
/// `(lon_deg, lat_deg, r)`.
#[must_use]
pub fn icrs_to_ecliptic_of_date(v: [f64; 3], jd_tt: f64) -> (f64, f64, f64) {
    to_spherical(mat_vec(&icrs_to_mean_ecliptic_matrix(jd_tt), v))
}

// ---------------------------------------------------------------------------
// FK5 ↔ ICRS
// ---------------------------------------------------------------------------

/// FK5 → ICRS (Hipparcos) orientation matrix.
///
/// The FK5 frame is rotated from the ICRS by (−19.9, −9.1, +22.9) mas about
/// (x, y, z) (Feissel & Mignard 1998; SOFA/ERFA `fk5hip`).
#[must_use]
pub fn fk5_to_icrs_matrix() -> Matrix3 {
    rotation_from_vector([-19.9e-3 * AS2R, -9.1e-3 * AS2R, 22.9e-3 * AS2R])
}

/// Convert an FK5 (J2000.0) right ascension and declination to the ICRS.
///
/// Orientation only: the FK5 spin relative to the ICRS (≤ 0.7 mas/yr) acts
/// through proper motion and is not applied to a bare position.
///
/// # Examples
///
/// ```
/// # use jyotish::frames::{fk5_to_icrs, icrs_to_fk5};
/// let (ra, dec) = fk5_to_icrs(101.287_155, -16.716_116);
/// // The frames differ by a few tens of milliarcseconds.
/// assert!((ra - 101.287_155).abs() * 3600.0 < 0.05);
/// let (ra0, dec0) = icrs_to_fk5(ra, dec);
/// assert!((ra0 - 101.287_155).abs() < 1e-12 && (dec0 + 16.716_116).abs() < 1e-12);
/// ```
#[must_use]
pub fn fk5_to_icrs(ra_deg: f64, dec_deg: f64) -> (f64, f64) {
    let (ra, dec, _) = to_spherical(mat_vec(
        &fk5_to_icrs_matrix(),
        to_cartesian(ra_deg, dec_deg, 1.0),
    ));
    (ra, dec)
}

/// Convert an ICRS right ascension and declination to FK5 (J2000.0).
///
/// Inverse of [`fk5_to_icrs`].
#[must_use]
pub fn icrs_to_fk5(ra_deg: f64, dec_deg: f64) -> (f64, f64) {
    let m = transpose(&fk5_to_icrs_matrix());
    let (ra, dec, _) = to_spherical(mat_vec(&m, to_cartesian(ra_deg, dec_deg, 1.0)));
    (ra, dec)
}

// ---------------------------------------------------------------------------
// VSOP87 → FK5
// ---------------------------------------------------------------------------

/// Correct a VSOP87 ecliptic position (mean ecliptic and equinox of date) to
/// the FK5 system (Meeus eq. 32.3):
///
/// ```text
/// λ′ = L − 1.397° T − 0.00031° T²
/// Δλ = −0.09033″ + 0.03916″ (cos λ′ + sin λ′) tan β
/// Δβ = +0.03916″ (cos λ′ − sin λ′)
/// ```
///
/// `jd` is the Julian Date (TT). Returns the corrected `(lon_deg, lat_deg)`.
#[must_use]
pub fn vsop87_to_fk5(lon_deg: f64, lat_deg: f64, jd: f64) -> (f64, f64) {
    let t = julian_centuries(jd);
    let lp = (lon_deg - 1.397 * t - 0.000_31 * t * t).to_radians();
    let (s, c) = lp.sin_cos();
    let dlon = -0.090_33 + 0.039_16 * (c + s) * lat_deg.to_radians().tan();
    let dlat = 0.039_16 * (c - s);
    (
        normalize_degrees(lon_deg + dlon / 3600.0),
        lat_deg + dlat / 3600.0,
    )
}

/// Bring a VSOP87D position onto the frame the rest of the crate uses.
///
/// VSOP87D is referred to its own dynamical ecliptic and to an equinox of
/// date carried with the IAU 1976 precession rate. Everything else in jyotish
/// (TOP2013, ELP/MPP02, the JPL reader, the [`icrs_to_ecliptic_of_date`]
/// rotations) is ICRS-tied and uses IAU 2006 precession. This applies
///
/// 1. the VSOP87 → FK5 correction ([`vsop87_to_fk5`], ≈ −0.09″ in λ), and
/// 2. the difference between the IAU 1976 (Lieske) and IAU 2006 (P03) general
///    precession in longitude, `0.300405″ t + 0.0056952″ t² − 0.00008564″ t³`
///    (0.30″ per century — negligible near J2000.0, but it would otherwise
///    set VSOP87D bodies drifting against the TOP2013 and ELP/MPP02 ones).
///
/// Against JPL DE441 this halves the Sun's apparent-position error
/// (0.093″ → ~0.04″ rms, 1968–2024).
#[must_use]
pub fn vsop87d_to_iau2006(lon_deg: f64, lat_deg: f64, jd: f64) -> (f64, f64) {
    let (lon, lat) = vsop87_to_fk5(lon_deg, lat_deg, jd);
    let t = julian_centuries(jd);
    let dp = ((-0.000_085_64 * t + 0.005_695_2) * t + 0.300_405) * t / 3600.0;
    (normalize_degrees(lon - dp), lat)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn assert_matrix(m: &Matrix3, expect: &Matrix3, tol: f64, what: &str) {
        for i in 0..3 {
            for j in 0..3 {
                assert!(
                    (m[i][j] - expect[i][j]).abs() < tol,
                    "{what}[{i}][{j}] = {} vs {}",
                    m[i][j],
                    expect[i][j]
                );
            }
        }
    }

    #[test]
    fn bias_and_precession_match_erfa_bp06() {
        // ERFA t_bp06: eraBp06(2400000.5, 50123.9999, rb, rp, rbp).
        let jd = 2_400_000.5 + 50_123.999_9;
        let rb = [
            [
                0.999_999_999_999_994_2,
                -0.707_836_896_097_155_7e-7,
                0.805_621_397_761_318_6e-7,
            ],
            [
                0.707_836_869_463_767_4e-7,
                0.999_999_999_999_996_9,
                0.330_594_374_298_913_4e-7,
            ],
            [
                -0.805_621_421_162_005_7e-7,
                -0.330_594_317_274_058_7e-7,
                0.999_999_999_999_996_2,
            ],
        ];
        let rp = [
            [
                0.999_999_550_486_496,
                0.869_611_257_885_540_5e-3,
                0.377_892_929_334_139e-3,
            ],
            [
                -0.869_611_256_051_018_6e-3,
                0.999_999_621_888_045_9,
                -0.169_164_616_894_189_6e-6,
            ],
            [
                -0.377_892_933_555_760_3e-3,
                -0.159_455_404_078_649_5e-6,
                0.999_999_928_598_450_1,
            ],
        ];
        let rbp = [
            [
                0.999_999_550_517_600_7,
                0.869_540_461_734_820_8e-3,
                0.377_973_520_186_558_9e-3,
            ],
            [
                -0.869_540_472_377_203_1e-3,
                0.999_999_621_949_602_7,
                -0.136_175_249_708_027e-6,
            ],
            [
                -0.377_973_495_703_408_9e-3,
                -0.192_488_084_789_445_7e-6,
                0.999_999_928_567_997_2,
            ],
        ];
        // 1e-12 rad = 0.2 mas.
        assert_matrix(&frame_bias_matrix(), &rb, 1e-12, "rb");
        assert_matrix(&precession_matrix(jd), &rp, 1e-12, "rp");
        assert_matrix(&icrs_to_mean_equator_matrix(jd), &rbp, 1e-12, "rbp");
    }

    #[test]
    fn fk5_to_icrs_matches_erfa_fk52h() {
        // ERFA t_fk52h position part: (1.76779433, −0.2917517103) rad FK5 →
        // (1.767794226299947632, −0.2917516070530391757) rad ICRS.
        let (ra, dec) = fk5_to_icrs(
            1.767_794_33_f64.to_degrees(),
            (-0.291_751_710_3_f64).to_degrees(),
        );
        assert!(
            (ra.to_radians() - 1.767_794_226_299_947_6).abs() < 1e-13,
            "ra {ra}"
        );
        assert!(
            (dec.to_radians() + 0.291_751_607_053_039_2).abs() < 1e-13,
            "dec {dec}"
        );
    }

    #[test]
    fn icrs_to_ecliptic_at_j2000_is_bias_plus_obliquity() {
        // The ICRS x axis sits 14.6 mas from the J2000.0 equinox in RA.
        let (lon, lat, r) = icrs_to_ecliptic_of_date([1.0, 0.0, 0.0], 2_451_545.0);
        assert!((r - 1.0).abs() < 1e-15);
        let lon_mas = if lon > 180.0 { lon - 360.0 } else { lon } * 3.6e6;
        assert!(
            lon_mas.abs() < 30.0 && lat.abs() * 3.6e6 < 30.0,
            "{lon_mas} mas, {lat}"
        );
    }

    #[test]
    fn spherical_roundtrip() {
        let v = to_cartesian(123.4, -45.6, 7.8);
        let (lon, lat, r) = to_spherical(v);
        assert!(
            (lon - 123.4).abs() < 1e-12 && (lat + 45.6).abs() < 1e-12 && (r - 7.8).abs() < 1e-12
        );
    }

    #[test]
    fn vsop87_fk5_correction_meeus_32a() {
        // Meeus Ex. 32.a/33.a: the FK5 correction is a few hundredths of an
        // arcsecond; at β = 0 only the −0.09033″ term and Δβ remain.
        let (lon, lat) = vsop87_to_fk5(26.114_28, 0.0, 2_448_976.5);
        assert!(((lon - 26.114_28) * 3600.0 + 0.090_33).abs() < 1e-6);
        assert!((lat * 3600.0).abs() < 0.04);
    }
}
