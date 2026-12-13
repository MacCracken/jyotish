//! Zodiac signs and constellations — tropical, sidereal, bounds, cusps.
//!
//! Provides tropical (Western) and sidereal (Vedic/IAU) zodiac sign lookup,
//! sign boundary computation, and the Lahiri ayanamsa for converting between
//! the two systems.
//!
//! All longitudes are ecliptic, in degrees \[0, 360).

use crate::calendar::julian_centuries;
use crate::coords::normalize_degrees;
use serde::{Deserialize, Serialize};
use std::fmt;

// ---------------------------------------------------------------------------
// Zodiac sign enum
// ---------------------------------------------------------------------------

/// The twelve zodiac signs.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Sign {
    /// Aries (0°–30°)
    Aries,
    /// Taurus (30°–60°)
    Taurus,
    /// Gemini (60°–90°)
    Gemini,
    /// Cancer (90°–120°)
    Cancer,
    /// Leo (120°–150°)
    Leo,
    /// Virgo (150°–180°)
    Virgo,
    /// Libra (180°–210°)
    Libra,
    /// Scorpio (210°–240°)
    Scorpio,
    /// Sagittarius (240°–270°)
    Sagittarius,
    /// Capricorn (270°–300°)
    Capricorn,
    /// Aquarius (300°–330°)
    Aquarius,
    /// Pisces (330°–360°)
    Pisces,
}

/// All signs in order, starting from Aries.
pub const SIGNS: [Sign; 12] = [
    Sign::Aries,
    Sign::Taurus,
    Sign::Gemini,
    Sign::Cancer,
    Sign::Leo,
    Sign::Virgo,
    Sign::Libra,
    Sign::Scorpio,
    Sign::Sagittarius,
    Sign::Capricorn,
    Sign::Aquarius,
    Sign::Pisces,
];

impl Sign {
    /// The zero-based index of this sign (Aries = 0, Pisces = 11).
    #[must_use]
    #[inline]
    pub fn index(self) -> usize {
        match self {
            Self::Aries => 0,
            Self::Taurus => 1,
            Self::Gemini => 2,
            Self::Cancer => 3,
            Self::Leo => 4,
            Self::Virgo => 5,
            Self::Libra => 6,
            Self::Scorpio => 7,
            Self::Sagittarius => 8,
            Self::Capricorn => 9,
            Self::Aquarius => 10,
            Self::Pisces => 11,
        }
    }

    /// The ecliptic longitude where this sign begins (tropical, in degrees).
    #[must_use]
    #[inline]
    pub fn cusp_longitude(self) -> f64 {
        self.index() as f64 * 30.0
    }

    /// The element associated with this sign.
    #[must_use]
    #[inline]
    pub fn element(self) -> Element {
        match self.index() % 4 {
            0 => Element::Fire,
            1 => Element::Earth,
            2 => Element::Air,
            _ => Element::Water,
        }
    }

    /// The modality (quality) of this sign.
    #[must_use]
    #[inline]
    pub fn modality(self) -> Modality {
        match self.index() % 3 {
            0 => Modality::Cardinal,
            1 => Modality::Fixed,
            _ => Modality::Mutable,
        }
    }
}

impl fmt::Display for Sign {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let name = match self {
            Self::Aries => "Aries",
            Self::Taurus => "Taurus",
            Self::Gemini => "Gemini",
            Self::Cancer => "Cancer",
            Self::Leo => "Leo",
            Self::Virgo => "Virgo",
            Self::Libra => "Libra",
            Self::Scorpio => "Scorpio",
            Self::Sagittarius => "Sagittarius",
            Self::Capricorn => "Capricorn",
            Self::Aquarius => "Aquarius",
            Self::Pisces => "Pisces",
        };
        write!(f, "{name}")
    }
}

// ---------------------------------------------------------------------------
// Element and Modality
// ---------------------------------------------------------------------------

/// Classical elements.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Element {
    /// Fire (Aries, Leo, Sagittarius)
    Fire,
    /// Earth (Taurus, Virgo, Capricorn)
    Earth,
    /// Air (Gemini, Libra, Aquarius)
    Air,
    /// Water (Cancer, Scorpio, Pisces)
    Water,
}

impl fmt::Display for Element {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Fire => write!(f, "Fire"),
            Self::Earth => write!(f, "Earth"),
            Self::Air => write!(f, "Air"),
            Self::Water => write!(f, "Water"),
        }
    }
}

/// Sign modalities (qualities).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Modality {
    /// Cardinal (Aries, Cancer, Libra, Capricorn)
    Cardinal,
    /// Fixed (Taurus, Leo, Scorpio, Aquarius)
    Fixed,
    /// Mutable (Gemini, Virgo, Sagittarius, Pisces)
    Mutable,
}

impl fmt::Display for Modality {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Cardinal => write!(f, "Cardinal"),
            Self::Fixed => write!(f, "Fixed"),
            Self::Mutable => write!(f, "Mutable"),
        }
    }
}

// ---------------------------------------------------------------------------
// Sign lookup
// ---------------------------------------------------------------------------

/// Position within a zodiac sign.
#[derive(Debug, Clone, Copy)]
pub struct SignPosition {
    /// The sign the longitude falls in.
    pub sign: Sign,
    /// Degrees within the sign (0.0..30.0).
    pub degrees_in_sign: f64,
}

/// Determine the tropical zodiac sign for a given ecliptic longitude.
///
/// # Examples
///
/// ```
/// # use jyotish::zodiac::{tropical_sign, Sign};
/// let pos = tropical_sign(45.0);
/// assert_eq!(pos.sign, Sign::Taurus);
/// assert!((pos.degrees_in_sign - 15.0).abs() < 1e-10);
/// ```
#[must_use]
#[inline]
pub fn tropical_sign(longitude_deg: f64) -> SignPosition {
    let lon = normalize_degrees(longitude_deg);
    let index = (lon / 30.0) as usize;
    let index = index.min(11); // safety clamp for exactly 360.0
    SignPosition {
        sign: SIGNS[index],
        degrees_in_sign: lon - index as f64 * 30.0,
    }
}

/// Determine the sidereal zodiac sign for a given ecliptic longitude at a given Julian Date.
///
/// `longitude_deg` is an *apparent* tropical longitude (true equinox of
/// date, as returned by [`crate::apparent`]); it is converted with the true
/// Lahiri ayanamsa — see [`tropical_to_sidereal`].
///
/// # Examples
///
/// ```
/// # use jyotish::zodiac::{sidereal_sign, Sign};
/// // At J2000.0, the ayanamsa is ~23.85°, so 45° tropical → ~21° sidereal → Aries
/// let pos = sidereal_sign(45.0, 2_451_545.0);
/// assert_eq!(pos.sign, Sign::Aries);
/// ```
#[must_use]
#[inline]
pub fn sidereal_sign(longitude_deg: f64, jd: f64) -> SignPosition {
    tropical_sign(tropical_to_sidereal(longitude_deg, jd))
}

// ---------------------------------------------------------------------------
// Ayanamsa
// ---------------------------------------------------------------------------

/// Reference epoch of the Lahiri ayanamsa: 1956 March 21, 0h TT.
const LAHIRI_T0_JD: f64 = 2_435_553.5;

/// Mean Lahiri ayanamsa at [`LAHIRI_T0_JD`]: the Indian Calendar Reform
/// Committee / *Indian Astronomical Ephemeris* true value 23°15′00.658″
/// minus that date's nutation in longitude (0.004658035°, Wahr 1980).
const LAHIRI_MEAN_AT_T0: f64 = 23.250_182_778 - 0.004_658_035;

/// Mean Lahiri (*Chitrapaksha*) ayanamsa in degrees for a Julian Date (TT).
///
/// The ayanamsa is the tropical longitude of the sidereal zodiac's origin,
/// which moves with the precession of the equinoxes. The Lahiri definition,
/// used by the Indian government's *Rashtriya Panchang*, fixes its mean
/// value at 23.245524743° on 1956 March 21 0h TT (the official true value
/// 23°15′00.658″ less nutation). As in Swiss Ephemeris (`SE_SIDM_LAHIRI`)
/// it is carried to J2000.0 with the IAU 1976 general precession the
/// *Indian Astronomical Ephemeris* used, and from J2000.0 to the date with
/// IAU 2006 general precession (p_A). This gives 23.857 09° (23°51′25.5″)
/// at J2000.0. (Mixing the two precession models means the value carried
/// back to 1956 differs from the anchor by 0.13″ — the same trade-off Swiss
/// Ephemeris makes to reproduce the *Indian Astronomical Ephemeris*.)
///
/// This is the *mean* ayanamsa, for longitudes referred to the mean
/// equinox (e.g. geometric positions); for apparent (true-equinox)
/// longitudes use [`lahiri_ayanamsa_true`]. Releases before 1.1.0 used a
/// rounded 23.85° at J2000.0 (25″ low).
///
/// # Examples
///
/// ```
/// # use jyotish::zodiac::lahiri_ayanamsa;
/// let aya = lahiri_ayanamsa(2_451_545.0); // J2000.0
/// assert!((aya - 23.857_09).abs() < 1e-5, "got {aya}"); // 23°51′25.5″
/// ```
#[must_use]
pub fn lahiri_ayanamsa(jd: f64) -> f64 {
    // IAU 1976 (Lieske) general precession from J2000.0 to the reference
    // epoch (Meeus eq. 21.5 with T = 0); negated to run t0 → J2000.0.
    let t0 = julian_centuries(LAHIRI_T0_JD);
    let lieske_t0_to_j2000 = -((-0.000_006 * t0 + 1.111_13) * t0 + 5_029.096_6) * t0 / 3600.0;
    LAHIRI_MEAN_AT_T0
        + lieske_t0_to_j2000
        + crate::nutation::precession_longitude(julian_centuries(jd))
}

/// True Lahiri ayanamsa: [`lahiri_ayanamsa`] plus the nutation in longitude
/// (IAU 2000B). Subtract this from apparent (true-equinox) longitudes.
///
/// # Examples
///
/// ```
/// # use jyotish::zodiac::lahiri_ayanamsa_true;
/// // Near the official 23°15′00.658″ at the 1956 reference epoch (see
/// // `lahiri_ayanamsa` for the 0.13″ precession-model offset).
/// let aya = lahiri_ayanamsa_true(2_435_553.5);
/// assert!((aya - 23.250_182_778).abs() * 3600.0 < 0.25, "got {aya}");
/// ```
#[must_use]
pub fn lahiri_ayanamsa_true(jd: f64) -> f64 {
    lahiri_ayanamsa(jd) + crate::nutation::nutation_longitude(jd)
}

/// Convert an apparent tropical ecliptic longitude to sidereal (Lahiri).
///
/// `longitude_deg` is referred to the true equinox of date — what the
/// crate's apparent-position functions return — so the true ayanamsa
/// ([`lahiri_ayanamsa_true`]) is subtracted. For a mean-equinox (geometric)
/// longitude, subtract [`lahiri_ayanamsa`] instead; the two differ by the
/// nutation in longitude (≤ 17″).
#[must_use]
#[inline]
pub fn tropical_to_sidereal(longitude_deg: f64, jd: f64) -> f64 {
    normalize_degrees(longitude_deg - lahiri_ayanamsa_true(jd))
}

/// Convert a sidereal (Lahiri) longitude to an apparent tropical longitude;
/// the inverse of [`tropical_to_sidereal`].
#[must_use]
#[inline]
pub fn sidereal_to_tropical(longitude_deg: f64, jd: f64) -> f64 {
    normalize_degrees(longitude_deg + lahiri_ayanamsa_true(jd))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tropical_sign_boundaries() {
        for (i, &sign) in SIGNS.iter().enumerate() {
            let lon = i as f64 * 30.0 + 0.001;
            let pos = tropical_sign(lon);
            assert_eq!(pos.sign, sign, "wrong sign at {lon}°");
        }
    }

    #[test]
    fn tropical_sign_degrees_in_sign() {
        let pos = tropical_sign(45.0);
        assert_eq!(pos.sign, Sign::Taurus);
        assert!((pos.degrees_in_sign - 15.0).abs() < 1e-10);
    }

    #[test]
    fn tropical_sign_zero() {
        let pos = tropical_sign(0.0);
        assert_eq!(pos.sign, Sign::Aries);
        assert!(pos.degrees_in_sign.abs() < 1e-10);
    }

    #[test]
    fn tropical_sign_near_360() {
        let pos = tropical_sign(359.99);
        assert_eq!(pos.sign, Sign::Pisces);
    }

    #[test]
    fn sidereal_sign_j2000() {
        // At J2000.0, ayanamsa ≈ 23.85°
        // 45° tropical - 23.85° = ~21.15° sidereal → Aries
        let pos = sidereal_sign(45.0, 2_451_545.0);
        assert_eq!(pos.sign, Sign::Aries);
    }

    #[test]
    fn lahiri_ayanamsa_j2000() {
        // Anchor + IAU 1976 precession 1956 → J2000 (2201.643″):
        // 23.245 524 743° + 0.611 567° = 23.857 092° (Swiss Ephemeris
        // SE_SIDM_LAHIRI: 23°51′25.5″).
        let aya = lahiri_ayanamsa(2_451_545.0);
        assert!((aya - 23.857_092).abs() * 3600.0 < 0.01, "got {aya}");
        // Carried back to 1956 with IAU 2006 it lands 0.13″ from the anchor
        // (the difference between the IAU 1976 and 2006 precession rates).
        let at_t0 = lahiri_ayanamsa(LAHIRI_T0_JD);
        let off = (at_t0 - LAHIRI_MEAN_AT_T0) * 3600.0;
        assert!((0.12..0.14).contains(&off), "offset {off}″");
    }

    #[test]
    fn true_ayanamsa_is_mean_plus_nutation() {
        let jd = 2_460_310.5;
        let d = (lahiri_ayanamsa_true(jd) - lahiri_ayanamsa(jd)) * 3600.0;
        assert!(d.abs() < 18.0 && d != 0.0, "{d}″");
        // Round trip through the true ayanamsa.
        let sid = tropical_to_sidereal(200.0, jd);
        assert!((sidereal_to_tropical(sid, jd) - 200.0).abs() < 1e-10);
    }

    #[test]
    fn lahiri_ayanamsa_increases() {
        let aya_2000 = lahiri_ayanamsa(2_451_545.0);
        let aya_2100 = lahiri_ayanamsa(2_451_545.0 + 36525.0);
        assert!(aya_2100 > aya_2000, "ayanamsa should increase over time");
    }

    #[test]
    fn tropical_sidereal_roundtrip() {
        let jd = 2_451_545.0;
        let lon = 123.456;
        let sid = tropical_to_sidereal(lon, jd);
        let restored = sidereal_to_tropical(sid, jd);
        assert!((restored - lon).abs() < 1e-10);
    }

    #[test]
    fn sign_properties() {
        assert_eq!(Sign::Aries.element(), Element::Fire);
        assert_eq!(Sign::Aries.modality(), Modality::Cardinal);
        assert_eq!(Sign::Taurus.element(), Element::Earth);
        assert_eq!(Sign::Taurus.modality(), Modality::Fixed);
        assert_eq!(Sign::Gemini.element(), Element::Air);
        assert_eq!(Sign::Gemini.modality(), Modality::Mutable);
        assert_eq!(Sign::Cancer.element(), Element::Water);
        assert_eq!(Sign::Cancer.modality(), Modality::Cardinal);
    }

    #[test]
    fn sign_display() {
        assert_eq!(Sign::Sagittarius.to_string(), "Sagittarius");
        assert_eq!(Sign::Pisces.to_string(), "Pisces");
    }

    #[test]
    fn sign_cusp_longitudes() {
        assert!((Sign::Aries.cusp_longitude() - 0.0).abs() < 1e-10);
        assert!((Sign::Cancer.cusp_longitude() - 90.0).abs() < 1e-10);
        assert!((Sign::Libra.cusp_longitude() - 180.0).abs() < 1e-10);
        assert!((Sign::Capricorn.cusp_longitude() - 270.0).abs() < 1e-10);
    }

    #[test]
    fn sign_serde_roundtrip() {
        let sign = Sign::Scorpio;
        let json = serde_json::to_string(&sign).unwrap();
        let restored: Sign = serde_json::from_str(&json).unwrap();
        assert_eq!(restored, sign);
    }

    #[test]
    fn tiny_negative_longitude_is_aries_zero() {
        // normalize_degrees(-1e-15) used to return 360.0 → Pisces 30°.
        let pos = tropical_sign(-1e-15);
        assert_eq!(pos.sign, Sign::Aries);
        assert!(pos.degrees_in_sign < 1e-9);
    }
}
