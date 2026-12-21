# Contributing to jyotish

jyotish is being ported from Rust to Cyrius ([port plan](docs/development/jyotish-port-plan.md)). The Rust crate 1.1.0 is frozen in
`rust-old/` as the functional spec: it is read as text, never edited, compiled or run.

## Getting Started

```bash
git clone https://github.com/MacCracken/jyotish.git
cd jyotish
cyrius deps                               # vendors the pinned stdlib into lib/
cyrius build src/main.cyr build/jyotish
cyrius test
```

You need the Cyrius toolchain at the version pinned in `cyrius.cyml`. The reference tooling also needs Python 3 (standard library only),
MPFR (`libmpfr.so.6`) and gcc; the three-target runs need `qemu-aarch64` and `wine`. No Rust.

## Process

[CLAUDE.md](CLAUDE.md) has the work loop, the cleanliness check and the porting, language and f64 rules. They hold for every
contributor.

`bash scripts/gates.sh` runs every check in a few minutes, as CI does, and has to be green. The oracle's long runs leave records that it checks; after
changing a model, a truth or the published record, run `scripts/oracle/truth_mutants.py .` and `scripts/oracle/records.py --write <run> .` first. The models read the publishers' own files, so fetch those once
first: `python3 -I -B scripts/oracle/published.py --fetch .` (73 MB, at pinned hashes). Without them the gate skips the truth gate and
says so.

## Guidelines

- Astronomical functions validate their inputs (dates, coordinate bounds). One that can fail returns a `JYOTISH_ERR_*` code.
- Reuse the library's constants rather than repeating literals; a new one cites its source.
- Tables and constants are generated from their published sources, and regenerated, never edited by hand.
- Sum a series with Kahan compensation.
- Normalize an angle before returning it: longitude to 0..360, latitude to −90..90.
- Every public function has a doc comment with its formula or source, and its units.
- Every accuracy claim has a test against an independent reference: JPL Horizons, ERFA, a published almanac or a worked example. Never
  an arbitrary number, and never what an implementation printed.
- Suites are named by topic, never by sequence. A test that ports Rust tests names them in its comment:
  `# rust src/coords.rs: normalize_degrees_wraps, …`.
- A bug fix comes with a regression test.

## License

By contributing you agree that your contributions will be licensed under GPL-3.0-only.
