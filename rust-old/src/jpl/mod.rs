//! JPL DE planetary and lunar ephemerides read from NAIF SPK kernels.
//!
//! The JPL Development Ephemerides (DE440, DE441, …; Park et al. 2021, *AJ*
//! 161:105) are distributed by NAIF as binary SPK kernels (`.bsp`) in the
//! Double precision Array File (DAF) format. [`SpkFile`] reads them in safe
//! Rust, with no dependencies:
//!
//! - both byte orders (`LTL-IEEE` and `BIG-IEEE`);
//! - segment types 2 (Chebyshev position, velocity by differentiation) and
//!   3 (Chebyshev position and velocity) — the types every DE kernel uses;
//! - only the J2000 frame (NAIF frame code 1), which for DE4xx kernels *is*
//!   the ICRF.
//!
//! Only the file record, the segment summaries and each segment's 4-word
//! directory are read at [`SpkFile::open`]; each evaluation then reads the
//! single Chebyshev record it needs (≈ 0.1–0.4 kB) with one seek + read, and
//! the last record read per segment is cached. Kernels run from 32 MB
//! (`de440s.bsp`) to 1.6 GB (each half of DE441), so none is read whole.
//!
//! Recommended kernels (<https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/>):
//! `de440s.bsp` (32 MB, 1849–2150), `de440.bsp` (114 MB, 1550–2650), and
//! `de441_part-1.bsp` / `de441_part-2.bsp` (−13200 to 1969 / 1969 to 17191).
//!
//! # Time scale
//!
//! SPK epochs are TDB seconds past J2000.0 ([`SpkFile::state_et`]) or TDB
//! Julian Dates ([`SpkFile::state`]). TT may be passed instead: TDB − TT is
//! periodic with amplitude ≤ 1.7 ms, which moves the Earth by ≤ 51 m and the
//! Moon's geocentric direction by ≤ 1 mas. [`SpkFile::apparent_position`]
//! takes TT and converts it to TDB with the two-term series of USNO Circular
//! 179, eq. 2.6.
//!
//! # NAIF IDs
//!
//! DE kernels give the Sun (10), the Earth–Moon barycentre (3) and the
//! planetary-system barycentres (1, 2, 4–9) relative to the solar-system
//! barycentre (0); the Earth (399) and Moon (301) relative to the EMB; and
//! Mercury (199) and Venus (299) relative to their (coincident) barycentres
//! 1 and 2. [`SpkFile::state`] chains segments through their common centre.
//! [`naif_id`] maps a [`Planet`] to its body-centre ID; when a kernel lacks
//! that body (DE440 has no 499 … 999), [`SpkFile::planet_id`] falls back to
//! the system barycentre — see its documentation for the size of that offset.
//!
//! # Example
//!
//! ```no_run
//! use jyotish::jpl::{SpkFile, EARTH};
//! use jyotish::Planet;
//!
//! let spk = SpkFile::open("de440s.bsp")?;
//! for seg in spk.segments() {
//!     println!("{} wrt {}: JD {}–{}", seg.target, seg.center, seg.start_jd(), seg.end_jd());
//! }
//! // Geocentric Moon, km and km/s in the ICRF.
//! let (pos, vel) = spk.state(301, EARTH, 2_460_000.5)?;
//! println!("Moon at {pos:?} km, moving at {vel:?} km/s");
//! // Apparent ecliptic-of-date position (TT).
//! let mars = spk.apparent_position(Planet::Mars, 2_460_000.5)?;
//! println!("Mars λ = {:.6}°", mars.position.longitude_deg);
//! # Ok::<(), jyotish::JyotishError>(())
//! ```
//!
//! [`SpkFile`]: crate::jpl::SpkFile
//! [`SpkFile::open`]: crate::jpl::SpkFile::open
//! [`SpkFile::state`]: crate::jpl::SpkFile::state
//! [`SpkFile::state_et`]: crate::jpl::SpkFile::state_et
//! [`SpkFile::apparent_position`]: crate::jpl::SpkFile::apparent_position
//! [`SpkFile::planet_id`]: crate::jpl::SpkFile::planet_id
//! [`naif_id`]: crate::jpl::naif_id
//! [`Planet`]: crate::planet::Planet

mod daf;
#[cfg(test)]
mod tests;

use std::fs::File;
use std::path::Path;
use std::sync::{Mutex, PoisonError};

use crate::aberration::{SUN_SCHWARZSCHILD_AU, deflect_by_sun};
use crate::apparent::{PositionType, TypedPosition};
use crate::calendar::J2000_0;
use crate::coords::normalize_degrees;
use crate::error::{JyotishError, Result};
use crate::frames::{icrs_to_mean_ecliptic_matrix, mat_vec, to_spherical};
use crate::nutation::nutation_longitude;
use crate::planet::{Planet, PlanetaryPosition};
use daf::{ChebKind, ChebLayout, Endian};

/// NAIF ID of the solar-system barycentre.
pub const SOLAR_SYSTEM_BARYCENTER: i32 = 0;

/// NAIF ID of the Earth–Moon barycentre.
pub const EARTH_MOON_BARYCENTER: i32 = 3;

/// NAIF ID of the Earth (geocentre).
pub const EARTH: i32 = 399;

/// NAIF ID of the Sun.
const SUN: i32 = 10;

/// NAIF frame code of J2000 (the ICRF for DE4xx kernels).
const J2000_FRAME: i32 = 1;

/// Seconds per day.
const SECONDS_PER_DAY: f64 = 86_400.0;

/// Astronomical unit in km (IAU 2012 Resolution B2).
const AU_KM: f64 = 149_597_870.7;

/// Speed of light in km/s.
const C_KM_S: f64 = 299_792.458;

/// Longest centre chain followed (DE kernels need at most 2 links).
const MAX_CHAIN: usize = 16;

/// The NAIF ID of a body's centre (NAIF *Integer ID Codes Required Reading*):
/// Sun 10, Moon 301, Mercury 199, Venus 299, Mars 499, Jupiter 599, Saturn
/// 699, Uranus 799, Neptune 899, Pluto 999.
///
/// The planetary-system barycentre is `id / 100` for the planets; see
/// [`SpkFile::planet_id`] for which one a kernel actually supplies.
///
/// # Examples
///
/// ```
/// # use jyotish::jpl::naif_id;
/// # use jyotish::Planet;
/// assert_eq!(naif_id(Planet::Moon), 301);
/// assert_eq!(naif_id(Planet::Jupiter), 599);
/// ```
#[must_use]
pub const fn naif_id(planet: Planet) -> i32 {
    match planet {
        Planet::Sun => SUN,
        Planet::Moon => 301,
        Planet::Mercury => 199,
        Planet::Venus => 299,
        Planet::Mars => 499,
        Planet::Jupiter => 599,
        Planet::Saturn => 699,
        Planet::Uranus => 799,
        Planet::Neptune => 899,
        Planet::Pluto => 999,
    }
}

/// One segment of an SPK kernel: Chebyshev data for `target` relative to
/// `center` over `[start_et, end_et]`.
#[derive(Debug, Clone, PartialEq)]
#[non_exhaustive]
pub struct SpkSegment {
    /// Segment identifier from the DAF name record (e.g. `"DE-0440LE-0440"`).
    pub name: String,
    /// NAIF ID of the body whose state the segment gives.
    pub target: i32,
    /// NAIF ID of the body the state is relative to.
    pub center: i32,
    /// NAIF frame code (1 = J2000/ICRF).
    pub frame: i32,
    /// SPK data type (2 and 3 are supported for evaluation).
    pub data_type: i32,
    /// Start of coverage, TDB seconds past J2000.0.
    pub start_et: f64,
    /// End of coverage, TDB seconds past J2000.0.
    pub end_et: f64,
}

impl SpkSegment {
    /// Start of coverage as a TDB Julian Date.
    #[must_use]
    pub fn start_jd(&self) -> f64 {
        J2000_0 + self.start_et / SECONDS_PER_DAY
    }

    /// End of coverage as a TDB Julian Date.
    #[must_use]
    pub fn end_jd(&self) -> f64 {
        J2000_0 + self.end_et / SECONDS_PER_DAY
    }
}

/// Mutable I/O state: the file handle and a one-record cache per segment.
#[derive(Debug)]
struct IoState {
    file: File,
    bytes: Vec<u8>,
    records: Vec<CachedRecord>,
}

/// The most recently read Chebyshev record of one segment.
#[derive(Debug, Default)]
struct CachedRecord {
    index: Option<usize>,
    words: Vec<f64>,
}

/// The segments linking a body to the root of its centre chain.
struct Chain {
    /// `nodes[0]` is the body, `nodes[len]` the root (0 for DE kernels).
    nodes: [i32; MAX_CHAIN + 1],
    /// `segs[i]` gives `nodes[i]` relative to `nodes[i + 1]`.
    segs: [usize; MAX_CHAIN],
    len: usize,
}

/// An open NAIF SPK kernel (JPL DE ephemeris).
///
/// The handle is `Send + Sync`: file reads and the record cache sit behind
/// a mutex, so one kernel can serve several threads.
#[derive(Debug)]
pub struct SpkFile {
    internal_name: String,
    segments: Vec<SpkSegment>,
    /// Directory of each segment; `None` for unsupported data types.
    layouts: Vec<Option<ChebLayout>>,
    endian: Endian,
    io: Mutex<IoState>,
}

impl SpkFile {
    /// Open an SPK kernel and read its segment directory.
    ///
    /// Reads the file record, the summary and name records, and the 4-word
    /// directory at the end of each type 2/3 segment; Chebyshev records are
    /// read on demand.
    ///
    /// # Errors
    ///
    /// [`JyotishError::Io`] if the file cannot be opened or read;
    /// [`JyotishError::EphemerisError`] if it is not a valid SPK/DAF file
    /// (wrong ID word, `ND`/`NI`, binary format, damaged FTP string,
    /// truncation, or an inconsistent segment directory).
    pub fn open(path: impl AsRef<Path>) -> Result<Self> {
        let path = path.as_ref();
        let mut file = File::open(path)?;
        let file_len = file.metadata()?.len();
        let index = daf::read_index(&mut file, file_len)?;

        let mut segments = Vec::with_capacity(index.summaries.len());
        let mut layouts = Vec::with_capacity(index.summaries.len());
        for s in &index.summaries {
            let kind = match s.data_type {
                2 => Some(ChebKind::Position),
                3 => Some(ChebKind::PositionVelocity),
                _ => None,
            };
            layouts.push(match kind {
                Some(k) => Some(ChebLayout::read(&mut file, index.endian, k, s, file_len)?),
                None => None,
            });
            segments.push(SpkSegment {
                name: s.name.clone(),
                target: s.target,
                center: s.center,
                frame: s.frame,
                data_type: s.data_type,
                start_et: s.start_et,
                end_et: s.end_et,
            });
        }
        tracing::debug!(
            path = %path.display(),
            segments = segments.len(),
            endian = ?index.endian,
            "opened SPK kernel"
        );

        let records = segments.iter().map(|_| CachedRecord::default()).collect();
        Ok(Self {
            internal_name: index.internal_name,
            segments,
            layouts,
            endian: index.endian,
            io: Mutex::new(IoState {
                file,
                bytes: Vec::new(),
                records,
            }),
        })
    }

    /// The kernel's internal file name (e.g. `"NIO2SPK"`).
    #[must_use]
    pub fn internal_name(&self) -> &str {
        &self.internal_name
    }

    /// All segments, in file order. When segments overlap, later ones take
    /// precedence (the SPK convention).
    #[must_use]
    pub fn segments(&self) -> &[SpkSegment] {
        &self.segments
    }

    /// The NAIF ID used for `planet` with this kernel: [`naif_id`] if the
    /// kernel has a segment for that body, otherwise the planetary-system
    /// barycentre (`id / 100`).
    ///
    /// DE440/DE441 give Mercury (199) and Venus (299) but only the
    /// barycentres of Mars … Pluto (4–9). The centre–barycentre offset is
    /// ≈ 0.2 m for Mars, ≈ 230 km for Jupiter (Galilean moons), ≈ 290 km
    /// for Saturn (Titan), ≈ 40 km for Uranus, ≈ 75 km for Neptune (Triton)
    /// and ≈ 2100 km for Pluto (Charon) — at most ≈ 75, 50, 3, 3.5 and
    /// 100 mas seen from the Earth. A kernel that also carries the planet
    /// centres (a DE merged with NAIF satellite ephemerides) removes it.
    #[must_use]
    pub fn planet_id(&self, planet: Planet) -> i32 {
        let id = naif_id(planet);
        if id > 100 && id % 100 == 99 && !self.segments.iter().any(|s| s.target == id) {
            id / 100
        } else {
            id
        }
    }

    /// Geometric state of `target` relative to `center` at `jd_tdb` (TDB
    /// Julian Date): position (km) and velocity (km/s) in the ICRF.
    ///
    /// A JD near 2.45 million resolves ~40 µs, i.e. ~1 m of the Earth's
    /// orbit; use [`Self::state_et`] for sub-metre work.
    ///
    /// # Errors
    ///
    /// As [`Self::state_et`].
    pub fn state(&self, target: i32, center: i32, jd_tdb: f64) -> Result<([f64; 3], [f64; 3])> {
        check_finite(jd_tdb)?;
        self.state_et(target, center, (jd_tdb - J2000_0) * SECONDS_PER_DAY)
    }

    /// Geometric state of `target` relative to `center` at `et` (TDB seconds
    /// past J2000.0): position (km) and velocity (km/s) in the ICRF.
    ///
    /// Each body is followed up its chain of segment centres (e.g. Moon 301 →
    /// EMB 3 → SSB 0) to the first body common to both chains, and the
    /// segment states are summed along the way. Where segments overlap, the
    /// one latest in the file is used.
    ///
    /// # Errors
    ///
    /// [`JyotishError::InvalidParameter`] for a non-finite epoch;
    /// [`JyotishError::EphemerisError`] if the epoch is outside the coverage
    /// of a needed segment, no chain connects the two bodies, a needed
    /// segment is of an unsupported type or frame, or a record is corrupt;
    /// [`JyotishError::Io`] on a read failure.
    pub fn state_et(&self, target: i32, center: i32, et: f64) -> Result<([f64; 3], [f64; 3])> {
        let s = self.state_vector(target, center, et)?;
        Ok(([s[0], s[1], s[2]], [s[3], s[4], s[5]]))
    }

    /// Apparent geocentric position of `planet` (Sun, Moon or planet) at
    /// `jd_tt` (TT Julian Date), on the true ecliptic and equinox of date.
    ///
    /// The kernel counterpart of [`crate::apparent::apparent_position`],
    /// following the IERS Conventions (2010) / SOFA vector formulation:
    ///
    /// 1. **Light-time** — with the Earth's barycentric position `E(t)`, the
    ///    body's barycentric position `B(t − τ)` is iterated on
    ///    `τ = |B(t − τ) − E(t)| / c` to 0.1 µs (the ≲ 0.2 ms Shapiro delay,
    ///    ≲ 10 m of motion, is ignored).
    /// 2. **Light deflection by the Sun** — SOFA `iauLd` with the Sun's
    ///    Schwarzschild radius (4 mas at 90° elongation, 1.75″ at the limb;
    ///    not applied to the Sun itself; planetary deflection is ignored).
    /// 3. **Stellar aberration** — fully relativistic (Lorentz) form with the
    ///    Earth's barycentric velocity, SOFA `iauAb`.
    /// 4. **Frame** — ICRF → mean ecliptic and equinox of date with
    ///    [`crate::frames::icrs_to_mean_ecliptic_matrix`] (frame bias, IAU
    ///    2006 precession and mean obliquity), then nutation in longitude
    ///    ([`crate::nutation::nutation_longitude`]) moves the mean equinox to
    ///    the true equinox; latitude is unchanged by nutation.
    ///
    /// `distance_au` is the astrometric (light-time-corrected) geocentric
    /// distance `|B(t − τ) − E(t)|`.
    ///
    /// # Accuracy
    ///
    /// JPL Horizons' apparent ecliptic coordinates (quantity 31) refer to its
    /// "IAU76/80 ecliptic of date" — J2000 obliquity 84381.448″ and no IAU
    /// 2000 frame bias — which is rotated from the IAU 2006 ecliptic used
    /// here by ≈ (35, 21, 48) mas about its x, y, z axes, i.e. up to ~50 mas
    /// in λ and ~40 mas in β. With that rotation removed, DE440 results
    /// match Horizons (DE441) over 1968–2024 to 0.7 mas rms, 2 mas max, for
    /// the Sun, Moon, Mercury, Venus and Mars (`tests/jpl.rs`). For the
    /// outer planets [`Self::planet_id`] may substitute the system
    /// barycentre (see there).
    ///
    /// # Errors
    ///
    /// [`JyotishError::InvalidParameter`] for a non-finite `jd_tt`; otherwise
    /// as [`Self::state_et`] (e.g. `jd_tt` outside the kernel's coverage).
    pub fn apparent_position(&self, planet: Planet, jd_tt: f64) -> Result<TypedPosition> {
        check_finite(jd_tt)?;
        let body = self.planet_id(planet);
        let et = (jd_tt - J2000_0) * SECONDS_PER_DAY + tdb_minus_tt(jd_tt);

        let earth = self.state_vector(EARTH, SOLAR_SYSTEM_BARYCENTER, et)?;
        let sun = self.state_vector(SUN, SOLAR_SYSTEM_BARYCENTER, et)?;
        let e_pos = [earth[0], earth[1], earth[2]];
        let sun_pos = [sun[0], sun[1], sun[2]];

        // 1. Light-time: body at t − τ, Earth at t. Each pass shrinks the
        //    error by ~v/c, so 3–4 passes reach 0.1 µs.
        let mut tau = 0.0;
        let mut body_pos = [0.0; 3];
        let mut rho = [0.0; 3];
        for _ in 0..10 {
            let b = self.state_vector(body, SOLAR_SYSTEM_BARYCENTER, et - tau)?;
            body_pos = [b[0], b[1], b[2]];
            rho = sub(body_pos, e_pos);
            let new_tau = norm(rho) / C_KM_S;
            let converged = (new_tau - tau).abs() < 1e-7;
            tau = new_tau;
            if converged {
                break;
            }
        }
        let dist_km = norm(rho);
        let mut p = scale(rho, 1.0 / dist_km);

        // 2. Gravitational deflection by the Sun.
        let sun_to_earth = sub(e_pos, sun_pos);
        let em_km = norm(sun_to_earth);
        let em = em_km / AU_KM;
        if body != SUN {
            let q = sub(body_pos, sun_pos);
            let q = scale(q, 1.0 / norm(q));
            p = deflect_by_sun(p, q, scale(sun_to_earth, 1.0 / em_km), em);
        }

        // 3. Aberration with the Earth's barycentric velocity.
        let beta = [earth[3] / C_KM_S, earth[4] / C_KM_S, earth[5] / C_KM_S];
        p = aberrate(p, beta, em);

        // 4. ICRF → mean ecliptic of date → true equinox of date.
        let (lon, lat, _) = to_spherical(mat_vec(&icrs_to_mean_ecliptic_matrix(jd_tt), p));
        let lon = normalize_degrees(lon + nutation_longitude(jd_tt));

        Ok(TypedPosition {
            position: PlanetaryPosition::new(
                planet,
                lon,
                lat,
                dist_km / AU_KM,
                crate::delta_t::tt_to_unix(jd_tt),
            ),
            position_type: PositionType::Apparent,
        })
    }

    /// `[x, y, z, vx, vy, vz]` of `target` relative to `center` at `et`.
    fn state_vector(&self, target: i32, center: i32, et: f64) -> Result<[f64; 6]> {
        check_finite(et)?;
        let ct = self.chain(target, et)?;
        let cc = self.chain(center, et)?;
        // First node of the target's chain that also lies on the centre's.
        let (it, ic) = (0..=ct.len)
            .find_map(|i| {
                cc.nodes[..=cc.len]
                    .iter()
                    .position(|&n| n == ct.nodes[i])
                    .map(|j| (i, j))
            })
            .ok_or_else(|| {
                JyotishError::EphemerisError(format!(
                    "SPK kernel has no common centre for {target} (chain ends at {}) and {center} (chain ends at {})",
                    ct.nodes[ct.len], cc.nodes[cc.len]
                ))
            })?;

        let mut out = [0.0; 6];
        for &seg in &ct.segs[..it] {
            let s = self.eval_segment(seg, et)?;
            out.iter_mut().zip(s).for_each(|(o, v)| *o += v);
        }
        for &seg in &cc.segs[..ic] {
            let s = self.eval_segment(seg, et)?;
            out.iter_mut().zip(s).for_each(|(o, v)| *o -= v);
        }
        Ok(out)
    }

    /// Follow `body`'s segment centres up to a body with no segment.
    fn chain(&self, body: i32, et: f64) -> Result<Chain> {
        let mut chain = Chain {
            nodes: [body; MAX_CHAIN + 1],
            segs: [0; MAX_CHAIN],
            len: 0,
        };
        let mut node = body;
        while node != SOLAR_SYSTEM_BARYCENTER {
            let Some(seg) = self.find_segment(node, et)? else {
                break;
            };
            let s = &self.segments[seg];
            if self.layouts[seg].is_none() {
                return Err(JyotishError::EphemerisError(format!(
                    "SPK segment {:?} for {node} has data type {}; only types 2 and 3 are supported",
                    s.name, s.data_type
                )));
            }
            if s.frame != J2000_FRAME {
                return Err(JyotishError::EphemerisError(format!(
                    "SPK segment {:?} for {node} is in frame {}; only J2000/ICRF (1) is supported",
                    s.name, s.frame
                )));
            }
            if chain.len == MAX_CHAIN || chain.nodes[..=chain.len].contains(&s.center) {
                return Err(JyotishError::EphemerisError(format!(
                    "SPK centre chain for {body} is cyclic or longer than {MAX_CHAIN}"
                )));
            }
            chain.segs[chain.len] = seg;
            chain.len += 1;
            chain.nodes[chain.len] = s.center;
            node = s.center;
        }
        Ok(chain)
    }

    /// The highest-precedence (latest) segment for `body` covering `et`;
    /// `None` if the kernel has no segment for `body` at all.
    fn find_segment(&self, body: i32, et: f64) -> Result<Option<usize>> {
        let mut coverage: Option<(f64, f64)> = None;
        for (i, s) in self.segments.iter().enumerate().rev() {
            if s.target == body {
                if s.start_et <= et && et <= s.end_et {
                    return Ok(Some(i));
                }
                let (a, b) = coverage.unwrap_or((s.start_et, s.end_et));
                coverage = Some((a.min(s.start_et), b.max(s.end_et)));
            }
        }
        match coverage {
            None => Ok(None),
            Some((a, b)) => Err(JyotishError::EphemerisError(format!(
                "SPK kernel has no data for body {body} at JD {:.4} TDB (segments span JD {:.4}–{:.4})",
                J2000_0 + et / SECONDS_PER_DAY,
                J2000_0 + a / SECONDS_PER_DAY,
                J2000_0 + b / SECONDS_PER_DAY,
            ))),
        }
    }

    /// State from one type 2/3 segment, reading its record if not cached.
    fn eval_segment(&self, seg: usize, et: f64) -> Result<[f64; 6]> {
        let Some(layout) = self.layouts[seg] else {
            return Err(JyotishError::EphemerisError(format!(
                "SPK segment type {} is not supported",
                self.segments[seg].data_type
            )));
        };
        let index = layout.record_index(et);
        // The cache holds no invariant a panic could break, so a poisoned
        // lock is safe to reuse.
        let mut io = self.io.lock().unwrap_or_else(PoisonError::into_inner);
        let IoState {
            file,
            bytes,
            records,
        } = &mut *io;
        let cached = &mut records[seg];
        if cached.index != Some(index) {
            cached.index = None;
            bytes.resize(layout.rsize * 8, 0);
            daf::read_at(file, layout.record_offset(index), bytes)?;
            self.endian.decode_words(bytes, &mut cached.words);
            cached.index = Some(index);
        }
        layout.evaluate(&cached.words, et)
    }
}

/// Reject a non-finite epoch.
fn check_finite(t: f64) -> Result<()> {
    if t.is_finite() {
        Ok(())
    } else {
        Err(JyotishError::InvalidParameter(format!(
            "epoch must be finite, got {t}"
        )))
    }
}

/// TDB − TT in seconds: `0.001657 sin g + 0.000014 sin 2g` with
/// `g = 357.53° + 0.98560028° (JD − 2451545.0)` (USNO Circular 179, eq.
/// 2.6); the omitted terms are some tens of µs.
#[must_use]
fn tdb_minus_tt(jd_tt: f64) -> f64 {
    let g = (357.53 + 0.985_600_28 * (jd_tt - J2000_0)).to_radians();
    0.001_657 * g.sin() + 0.000_014 * (2.0 * g).sin()
}

/// Stellar aberration, relativistic form (SOFA `iauAb`):
/// `p′ ∝ p √(1 − β²) + (1 + p·β / (1 + √(1 − β²))) β + (r_s/s)(β − (p·β) p)`,
/// with `β` the observer's barycentric velocity in units of c and `s` the
/// Sun–observer distance (AU). Returns a unit vector.
#[must_use]
fn aberrate(p: [f64; 3], beta: [f64; 3], s: f64) -> [f64; 3] {
    let bm1 = (1.0 - dot(beta, beta)).sqrt();
    let pdv = dot(p, beta);
    let w1 = 1.0 + pdv / (1.0 + bm1);
    let w2 = SUN_SCHWARZSCHILD_AU / s;
    let v = [0, 1, 2].map(|i| p[i] * bm1 + w1 * beta[i] + w2 * (beta[i] - pdv * p[i]));
    scale(v, 1.0 / norm(v))
}

#[inline]
fn sub(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

#[inline]
fn scale(a: [f64; 3], k: f64) -> [f64; 3] {
    [a[0] * k, a[1] * k, a[2] * k]
}

#[inline]
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

#[inline]
fn norm(a: [f64; 3]) -> f64 {
    dot(a, a).sqrt()
}

#[inline]
#[cfg(test)]
fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
