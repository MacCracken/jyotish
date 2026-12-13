//! Low-level reader for NAIF Double precision Array Files (DAF) holding SPK
//! data, and the Chebyshev segment types 2 and 3.
//!
//! Layout (NAIF *DAF Required Reading* and *SPK Required Reading*):
//!
//! - The file is a sequence of 1024-byte records, numbered from 1. Data are
//!   addressed in 8-byte words, also numbered from 1 (word `a` starts at byte
//!   `8 (a − 1)`).
//! - Record 1, the *file record*: ID word (`"DAF/SPK "`, or `"NAIF/DAF"` in
//!   pre-1995 files) at bytes 0–7; `ND`, `NI` (i32) at 8–15; the internal
//!   file name at 16–75; `FWARD`, `BWARD`, `FREE` (i32) at 76–87; the binary
//!   format `"LTL-IEEE"` / `"BIG-IEEE"` at 88–95; and the FTP validation
//!   string at 699–726.
//! - *Summary records* form a doubly linked list starting at `FWARD`. Each
//!   holds `NEXT`, `PREV`, `NSUM` (as doubles) followed by `NSUM` summaries of
//!   `ND + ⌈NI/2⌉` words; the following record holds the matching segment
//!   names, `8 (ND + ⌈NI/2⌉)` characters each.
//! - An SPK summary has `ND = 2`, `NI = 6`: the coverage start and end (TDB
//!   seconds past J2000) followed by the target, centre, frame, data type,
//!   and first / last word address of the segment.
//! - Types 2 and 3 store `N` fixed-length records of `RSIZE` words — `MID`,
//!   `RADIUS`, then Chebyshev coefficients for x, y, z (type 2) or x, y, z,
//!   vx, vy, vz (type 3) — followed by a 4-word directory
//!   `INIT, INTLEN, RSIZE, N`.

use std::fs::File;
use std::io::{Read, Seek, SeekFrom};

use crate::error::{JyotishError, Result};
use crate::num::KahanSum;

/// Bytes per DAF record.
pub(super) const RECORD_BYTES: usize = 1024;

/// Words (8-byte doubles) per DAF record.
const RECORD_WORDS: usize = RECORD_BYTES / 8;

/// FTP validation string written by the SPICE toolkit (DAF Required Reading,
/// "Detecting FTP corruption"). A mismatch means the file went through an
/// ASCII-mode transfer and its bytes are damaged.
const FTP_VALIDATION: &[u8; 28] = b"FTPSTR:\r:\n:\r\n:\r\x00:\x81:\x10\xce:ENDFTP";

/// Offset of the FTP validation string in the file record.
const FTP_OFFSET: usize = 699;

/// Upper bound on the words per Chebyshev record accepted from a file
/// (degree ~1600 for type 3) — far above any real kernel; it only stops a
/// corrupt directory from requesting a huge allocation.
const MAX_RECORD_WORDS: usize = 10_000;

/// Byte order of the numbers in a DAF.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Endian {
    /// `LTL-IEEE`: little-endian IEEE 754.
    Little,
    /// `BIG-IEEE`: big-endian IEEE 754.
    Big,
}

impl Endian {
    /// Decode one 8-byte word as a double.
    #[inline]
    fn word(self, w: [u8; 8]) -> f64 {
        match self {
            Self::Little => f64::from_le_bytes(w),
            Self::Big => f64::from_be_bytes(w),
        }
    }

    /// Decode the first 8 bytes of `b` as a double.
    #[inline]
    fn f64(self, b: &[u8]) -> f64 {
        let mut a = [0_u8; 8];
        a.copy_from_slice(&b[..8]);
        self.word(a)
    }

    /// Decode the first 4 bytes of `b` as a 32-bit integer.
    #[inline]
    fn i32(self, b: &[u8]) -> i32 {
        let mut a = [0_u8; 4];
        a.copy_from_slice(&b[..4]);
        match self {
            Self::Little => i32::from_le_bytes(a),
            Self::Big => i32::from_be_bytes(a),
        }
    }

    /// Decode a buffer of whole words into `out` (cleared first).
    pub(super) fn decode_words(self, bytes: &[u8], out: &mut Vec<f64>) {
        out.clear();
        out.extend(bytes.as_chunks::<8>().0.iter().map(|&w| self.word(w)));
    }
}

/// One SPK segment descriptor as stored in a summary record.
#[derive(Debug, Clone)]
pub(super) struct RawSummary {
    pub name: String,
    pub start_et: f64,
    pub end_et: f64,
    pub target: i32,
    pub center: i32,
    pub frame: i32,
    pub data_type: i32,
    pub start_word: i32,
    pub end_word: i32,
}

/// The parsed file record and segment summaries of an SPK file.
#[derive(Debug)]
pub(super) struct DafIndex {
    pub endian: Endian,
    pub internal_name: String,
    pub summaries: Vec<RawSummary>,
}

fn format_error(msg: impl Into<String>) -> JyotishError {
    JyotishError::EphemerisError(format!("SPK file: {}", msg.into()))
}

/// Read exactly `buf.len()` bytes at byte `offset`; a short file becomes an
/// [`JyotishError::EphemerisError`] rather than a bare I/O error.
pub(super) fn read_at(file: &mut File, offset: u64, buf: &mut [u8]) -> Result<()> {
    file.seek(SeekFrom::Start(offset))?;
    file.read_exact(buf).map_err(|e| {
        if e.kind() == std::io::ErrorKind::UnexpectedEof {
            format_error(format!(
                "truncated: {} bytes at offset {offset} lie past the end of the file",
                buf.len()
            ))
        } else {
            e.into()
        }
    })
}

/// Text field of a record, with trailing blanks and NULs removed.
fn text(bytes: &[u8]) -> String {
    let end = bytes
        .iter()
        .rposition(|&b| b != b' ' && b != 0)
        .map_or(0, |i| i + 1);
    String::from_utf8_lossy(&bytes[..end]).into_owned()
}

/// Determine the byte order from the format string, falling back to the
/// `ND`/`NI` values for files written before the format string existed.
fn detect_endian(rec: &[u8]) -> Result<Endian> {
    match &rec[88..96] {
        b"LTL-IEEE" => Ok(Endian::Little),
        b"BIG-IEEE" => Ok(Endian::Big),
        b"VAX-GFLT" | b"VAX-DFLT" => {
            Err(format_error("VAX floating-point files are not supported"))
        }
        _ => [Endian::Little, Endian::Big]
            .into_iter()
            .find(|e| e.i32(&rec[8..]) == 2 && e.i32(&rec[12..]) == 6)
            .ok_or_else(|| format_error("unrecognised binary format")),
    }
}

/// Read the file record and every segment summary.
pub(super) fn read_index(file: &mut File, file_len: u64) -> Result<DafIndex> {
    if file_len < RECORD_BYTES as u64 {
        return Err(format_error("shorter than one 1024-byte record"));
    }
    let mut rec = vec![0_u8; RECORD_BYTES];
    read_at(file, 0, &mut rec)?;

    match &rec[..8] {
        b"DAF/SPK " | b"NAIF/DAF" => {}
        other => {
            return Err(format_error(format!(
                "not an SPK kernel (ID word {:?})",
                String::from_utf8_lossy(other)
            )));
        }
    }
    if &rec[FTP_OFFSET..FTP_OFFSET + 7] == b"FTPSTR:"
        && &rec[FTP_OFFSET..FTP_OFFSET + FTP_VALIDATION.len()] != FTP_VALIDATION
    {
        return Err(format_error(
            "FTP validation string damaged (file transferred in ASCII mode?)",
        ));
    }
    let endian = detect_endian(&rec)?;
    let nd = endian.i32(&rec[8..]);
    let ni = endian.i32(&rec[12..]);
    if nd != 2 || ni != 6 {
        return Err(format_error(format!(
            "ND = {nd}, NI = {ni}; SPK requires ND = 2, NI = 6"
        )));
    }
    let internal_name = text(&rec[16..76]);
    let fward = endian.i32(&rec[76..]);

    // Summary size in words: ND doubles + NI ints packed two per word.
    const SUMMARY_WORDS: usize = 2 + 3;
    const MAX_SUMMARIES: usize = (RECORD_WORDS - 3) / SUMMARY_WORDS;
    let n_records = file_len / RECORD_BYTES as u64;

    let mut summaries = Vec::new();
    let mut names = vec![0_u8; RECORD_BYTES];
    let mut next = i64::from(fward);
    let mut visited = std::collections::HashSet::new();
    while next != 0 {
        // The summary record and its name record must both lie in the file,
        // and a well-formed list never revisits a record.
        if next < 1 || next as u64 >= n_records || !visited.insert(next) {
            return Err(format_error(format!(
                "bad or repeated summary record pointer {next} (file has {n_records} records)"
            )));
        }
        let offset = (next as u64 - 1) * RECORD_BYTES as u64;
        read_at(file, offset, &mut rec)?;
        read_at(file, offset + RECORD_BYTES as u64, &mut names)?;

        let words = |i: usize| endian.f64(&rec[8 * i..]);
        let (nxt, nsum) = (words(0), words(2));
        if !(0.0..=MAX_SUMMARIES as f64).contains(&nsum)
            || nsum.fract() != 0.0
            || !(nxt >= 0.0 && nxt < n_records as f64 && nxt.fract() == 0.0)
        {
            return Err(format_error(format!(
                "corrupt summary record {next} (NEXT = {nxt}, NSUM = {nsum})"
            )));
        }
        for k in 0..nsum as usize {
            let b = 8 * (3 + k * SUMMARY_WORDS);
            let ints = |j: usize| endian.i32(&rec[b + 16 + 4 * j..]);
            summaries.push(RawSummary {
                name: text(&names[k * 8 * SUMMARY_WORDS..(k + 1) * 8 * SUMMARY_WORDS]),
                start_et: endian.f64(&rec[b..]),
                end_et: endian.f64(&rec[b + 8..]),
                target: ints(0),
                center: ints(1),
                frame: ints(2),
                data_type: ints(3),
                start_word: ints(4),
                end_word: ints(5),
            });
        }
        next = nxt as i64;
    }

    Ok(DafIndex {
        endian,
        internal_name,
        summaries,
    })
}

// ---------------------------------------------------------------------------
// Chebyshev segments (types 2 and 3)
// ---------------------------------------------------------------------------

/// Which quantities a Chebyshev segment stores.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum ChebKind {
    /// Type 2: position only; velocity is the derivative of the series.
    Position,
    /// Type 3: separate series for position and velocity.
    PositionVelocity,
}

/// Directory of a type 2/3 segment, read once at open.
#[derive(Debug, Clone, Copy)]
pub(super) struct ChebLayout {
    pub kind: ChebKind,
    /// 0-based word index of the first record.
    pub first_word: u64,
    /// Start epoch of the first record (TDB s past J2000).
    pub init: f64,
    /// Length of each record's interval (s).
    pub intlen: f64,
    /// Words per record.
    pub rsize: usize,
    /// Number of records.
    pub n_records: usize,
    /// Coefficients per component (degree + 1).
    pub ncoef: usize,
}

impl ChebLayout {
    /// Read and validate the directory of a type 2 or 3 segment.
    pub(super) fn read(
        file: &mut File,
        endian: Endian,
        kind: ChebKind,
        summary: &RawSummary,
        file_len: u64,
    ) -> Result<Self> {
        let bad = |what: &str| {
            format_error(format!(
                "segment {:?} (target {}): {what}",
                summary.name, summary.target
            ))
        };
        let (start, end) = (i64::from(summary.start_word), i64::from(summary.end_word));
        if start < 1 || end < start + 3 || (end as u64) * 8 > file_len {
            return Err(bad("word addresses outside the file"));
        }
        let mut dir = [0_u8; 32];
        read_at(file, (end as u64 - 4) * 8, &mut dir)?;
        let w = |i: usize| endian.f64(&dir[8 * i..]);
        let (init, intlen, rsize, n) = (w(0), w(1), w(2), w(3));

        let components = match kind {
            ChebKind::Position => 3,
            ChebKind::PositionVelocity => 6,
        };
        if !(init.is_finite() && intlen.is_finite() && intlen > 0.0) {
            return Err(bad("invalid INIT/INTLEN in directory"));
        }
        if !(rsize >= (2 + components) as f64
            && rsize <= MAX_RECORD_WORDS as f64
            && rsize.fract() == 0.0
            && n >= 1.0
            && n.fract() == 0.0)
        {
            return Err(bad("invalid RSIZE/N in directory"));
        }
        let (rsize, n_records) = (rsize as usize, n as u64);
        if (rsize - 2) % components != 0 {
            return Err(bad("RSIZE does not match the segment type"));
        }
        // N records + 4-word directory fill the segment exactly.
        if n_records
            .checked_mul(rsize as u64)
            .and_then(|w| w.checked_add(4))
            != Some((end - start + 1) as u64)
        {
            return Err(bad("record count disagrees with segment length"));
        }
        Ok(Self {
            kind,
            first_word: start as u64 - 1,
            init,
            intlen,
            rsize,
            n_records: n_records as usize,
            ncoef: (rsize - 2) / components,
        })
    }

    /// Index of the record covering `et`, clamped to the segment.
    #[must_use]
    pub(super) fn record_index(&self, et: f64) -> usize {
        let x = ((et - self.init) / self.intlen).floor();
        if x <= 0.0 {
            0
        } else if x >= self.n_records as f64 {
            self.n_records - 1
        } else {
            x as usize
        }
    }

    /// Byte offset of record `index`.
    #[must_use]
    pub(super) fn record_offset(&self, index: usize) -> u64 {
        (self.first_word + (index * self.rsize) as u64) * 8
    }

    /// State `[x, y, z, vx, vy, vz]` (km, km/s) at `et` from a decoded
    /// record `[MID, RADIUS, coefficients…]`.
    ///
    /// With `s = (et − MID)/RADIUS ∈ [−1, 1]`, each component is
    /// `Σ cₖ Tₖ(s)`; for type 2 the velocity is `Σ cₖ T′ₖ(s) / RADIUS`.
    pub(super) fn evaluate(&self, rec: &[f64], et: f64) -> Result<[f64; 6]> {
        let (mid, radius) = (rec[0], rec[1]);
        if !(radius.is_finite() && radius > 0.0 && mid.is_finite()) {
            return Err(format_error("corrupt Chebyshev record (RADIUS ≤ 0)"));
        }
        let s = (et - mid) / radius;
        let n = self.ncoef;
        let series = |i: usize| &rec[2 + i * n..2 + (i + 1) * n];
        let mut out = [0.0; 6];
        match self.kind {
            ChebKind::Position => {
                for i in 0..3 {
                    let (p, dp) = chebyshev(series(i), s);
                    out[i] = p;
                    out[i + 3] = dp / radius;
                }
            }
            ChebKind::PositionVelocity => {
                for (i, o) in out.iter_mut().enumerate() {
                    *o = chebyshev(series(i), s).0;
                }
            }
        }
        Ok(out)
    }
}

/// Chebyshev series `Σ cₖ Tₖ(s)` and its derivative `Σ cₖ T′ₖ(s)`.
///
/// Uses the three-term recurrences `Tₖ₊₁ = 2s Tₖ − Tₖ₋₁` and
/// `T′ₖ₊₁ = 2Tₖ + 2s T′ₖ − T′ₖ₋₁` (as JPL's `testeph` and NAIF `CHBINT`),
/// with Kahan-compensated sums.
#[must_use]
pub(super) fn chebyshev(coeffs: &[f64], s: f64) -> (f64, f64) {
    let mut value = KahanSum::new();
    let mut deriv = KahanSum::new();
    let (mut t_prev, mut t) = (1.0, s);
    let (mut d_prev, mut d) = (0.0, 1.0);
    for (k, &c) in coeffs.iter().enumerate() {
        match k {
            0 => value.add(c),
            1 => {
                value.add(c * s);
                deriv.add(c);
            }
            _ => {
                let t_next = 2.0 * s * t - t_prev;
                let d_next = 2.0 * t + 2.0 * s * d - d_prev;
                (t_prev, t) = (t, t_next);
                (d_prev, d) = (d, d_next);
                value.add(c * t);
                deriv.add(c * d);
            }
        }
    }
    (value.sum(), deriv.sum())
}
