//! Accuracy regression against JPL Horizons (DE441).
//!
//! `tests/data/de441_apparent_geocentric.txt` holds apparent geocentric
//! ecliptic-of-date positions (Horizons quantity 31, ObsEcLon/ObsEcLat,
//! TT time scale) for the Sun (10), Moon (301), Mercury (199) … Neptune (899)
//! at 40 dates spaced 523.7 days apart from 1968-05-24 to 2024-04-22.
//! Columns: body id, JD (TT), distance (AU), λ (deg), β (deg).
//!
//! Horizons' "ecliptic of date" uses the IAU 1976/80 obliquity (84381.448″)
//! with the ICRF taken as the J2000.0 equator; jyotish uses IAU 2006
//! (84381.406″) with the frame bias. The two differ by a fixed ~50 mas
//! rotation (measured with the `jpl` feature: (35.3, 21.1, 47.5) mas about
//! the ecliptic x/y/z axes), so ~0.04″ of every residual here is convention,
//! not error.

use jyotish::Planet;
use jyotish::apparent::{apparent_moon, apparent_position, apparent_sun};

const DATA: &str = include_str!("data/de441_apparent_geocentric.txt");

fn body(id: u32) -> Option<Planet> {
    Some(match id {
        10 => Planet::Sun,
        301 => Planet::Moon,
        199 => Planet::Mercury,
        299 => Planet::Venus,
        499 => Planet::Mars,
        599 => Planet::Jupiter,
        699 => Planet::Saturn,
        799 => Planet::Uranus,
        899 => Planet::Neptune,
        _ => return None,
    })
}

/// (rms, max) of |Δλ cos β| and |Δβ| in arcseconds for one body.
fn errors(planet: Planet) -> (f64, f64, usize) {
    let mut sq = 0.0;
    let mut max = 0.0_f64;
    let mut n = 0;
    for line in DATA.lines() {
        let f: Vec<f64> = line
            .split_whitespace()
            .map(|x| x.parse().unwrap())
            .collect();
        if body(f[0] as u32) != Some(planet) {
            continue;
        }
        let (jd, lon_ref, lat_ref) = (f[1], f[3], f[4]);
        let pos = match planet {
            Planet::Sun => apparent_sun(jd),
            Planet::Moon => apparent_moon(jd),
            p => apparent_position(p, jd).unwrap(),
        }
        .position;
        let dlon = ((pos.longitude_deg - lon_ref + 540.0) % 360.0 - 180.0)
            * lat_ref.to_radians().cos()
            * 3600.0;
        let dlat = (pos.latitude_deg - lat_ref) * 3600.0;
        for d in [dlon, dlat] {
            sq += d * d;
            max = max.max(d.abs());
        }
        n += 2;
    }
    ((sq / n as f64).sqrt(), max, n / 2)
}

/// Bounds are ~1.5× the measured errors at release (1.1.0), so a real
/// regression trips them while truncation noise does not. (1.0.0 → 1.1.0:
/// Sun 0.09″ → 0.04″ rms, Moon 2.0″ → 0.04″, Jupiter 1315″ (corrupt tables
/// in 1.0.0; 0.19″ in 1.0.1) → 0.04″, Neptune 0.63″ → 0.05″, Pluto ~40″ → <1″.)
fn check(planet: Planet, rms_limit: f64, max_limit: f64) {
    let (rms, max, n) = errors(planet);
    println!("{planet:8} n={n} rms={rms:6.3}\" max={max:6.3}\"");
    assert_eq!(n, 40, "{planet}: reference rows missing");
    assert!(rms < rms_limit, "{planet}: rms {rms:.3}\" ≥ {rms_limit}\"");
    assert!(max < max_limit, "{planet}: max {max:.3}\" ≥ {max_limit}\"");
}

#[test]
fn sun_matches_de441() {
    // measured 0.040″ rms / 0.15″ max (VSOP87D, FK5 + IAU 2006 frame)
    check(Planet::Sun, 0.06, 0.23);
}

#[test]
fn moon_matches_de441() {
    // measured 0.039″ rms / 0.075″ max (ELP/MPP02, LLR constants, 0.1″
    // truncation; was 2.0″ / 6.3″ with the Meeus Ch. 47 series in 1.0.1)
    check(Planet::Moon, 0.06, 0.11);
}

#[test]
fn inner_planets_match_de441() {
    // measured 0.044 / 0.071 / 0.053″ rms; 0.19 / 0.44 / 0.23″ max
    check(Planet::Mercury, 0.07, 0.28);
    check(Planet::Venus, 0.11, 0.66);
    check(Planet::Mars, 0.08, 0.34);
}

#[test]
fn outer_planets_match_de441() {
    // TOP2013 + light deflection: measured 0.042 / 0.044 / 0.108 / 0.048″
    // rms; 0.09 / 0.09 / 0.28 / 0.10″ max (Uranus is INPOP10a's limit)
    check(Planet::Jupiter, 0.07, 0.14);
    check(Planet::Saturn, 0.07, 0.14);
    check(Planet::Uranus, 0.17, 0.42);
    check(Planet::Neptune, 0.08, 0.15);
}

/// Pluto (TOP2013; Keplerian elements before 1.1.0) against DE441 apparent
/// positions: id, JD (TT), JD, distance, Δdot, λ, β.
#[test]
fn pluto_matches_de441() {
    const PLUTO: &str = "\
999 2448724.5 2448724.500000000     28.8521107355463 -14.4771538  232.3619729  15.2249572
999 2448908.5 2448908.500000000     30.5287249551634  14.8645621  231.5936103  14.1904754
999 2448976.5 2448976.500000000     30.5015745335567 -16.3011305  234.2127810  14.1334586
999 2451545.0 2451545.000000000     31.0643586528609 -13.8018266  251.4547382  10.8552594
999 2461041.5 2461041.500000000     36.3280603315963  12.4891567  302.7185783  -3.7706929
999 2415020.5 2415020.500000000     46.0790175815587  11.9015980   75.2513932  -9.7769714";
    for line in PLUTO.lines() {
        let f: Vec<f64> = line
            .split_whitespace()
            .map(|x| x.parse().unwrap())
            .collect();
        let (jd, lon_ref, lat_ref) = (f[1], f[5], f[6]);
        let pos = apparent_position(Planet::Pluto, jd).unwrap().position;
        let dlon = ((pos.longitude_deg - lon_ref + 540.0) % 360.0 - 180.0)
            * lat_ref.to_radians().cos()
            * 3600.0;
        let dlat = (pos.latitude_deg - lat_ref) * 3600.0;
        println!("Pluto JD {jd}: Δλcosβ {dlon:7.1}\"  Δβ {dlat:7.1}\"");
        // TOP2013: < 1″ for 1992–2026, 3.6″ in 1900 (INPOP10a vs DE441).
        // 1.0.1's Keplerian elements: ~40″; 1.0.0's frame mix: −1301″ in 2026.
        assert!(
            dlon.abs() < 5.0 && dlat.abs() < 5.0,
            "JD {jd}: {dlon:.1}\", {dlat:.1}\""
        );
    }
}
