# Architecture Decision Records

Decisions about jyotish: what we chose, the context, and the consequences we accept.

- **Filename**: `NNN-kebab-case-title.md`, zero-padded to three digits. Never renumber.
- **One decision per ADR.** A later decision gets a new ADR, and the old one's status becomes `Superseded by NNN`.
- Accepted records are amended, never rewritten. Start from [`template.md`](template.md).

| ADR | Title | Status |
|---|---|---|
| [001](001-cyrius-port-rust-spec-accuracy-reference.md) | Port to Cyrius as 2.0.0: Rust 1.1.0 is the functional spec, accuracy is the reference | Accepted |
| [002](002-port-api-divergences.md) | The divergence register from Rust 1.1.0 | Accepted (rows appended as the port finds them) |
| [003](003-three-gates-truth-bits-sky.md) | Three gates: the truth, the bits and the sky | Accepted; P7 and P4 done |
| [004](004-correct-rounding-and-rust-float-semantics.md) | Correct rounding, and Rust's float semantics | Accepted; verified by P2 |
| [005](005-json-byte-compatible-with-1x.md) | JSON byte-compatible with 1.x | Accepted; verified by P5 |
| [006](006-series-tables-as-bit-patterns.md) | The series tables: the same terms, written as bit patterns | Accepted; P1 and P3 done |
| [007](007-light-time-callbacks.md) | The shape of the light-time callbacks | Accepted; checked by P1 |
| [008](008-orbital-bridge-on-falak.md) | The orbital bridge, on falak | Accepted |

The plan of record is the [port plan](../development/jyotish-port-plan.md). Why a decision was made lives here; what is non-obvious about
the code lives in [`../architecture/`](../architecture/); how to do something lives in [`../guides/`](../guides/).
