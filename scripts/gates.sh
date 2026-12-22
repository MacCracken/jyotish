#!/usr/bin/env bash
# jyotish — the full gate run (port plan §6, step 5): the lock, the reference and the truth gate, the build and bundle, the suites on
# three targets, the probes, hygiene, the ledgers, then benches, fuzzing and the audit. CI runs this script whole.
#
#   bash scripts/gates.sh                                                          # everything; logs in build/gates/
#   mkdir -p build/gates && bash scripts/gates.sh > build/gates/gates.log 2>&1     # the whole run in one file
#
# Rules (CLAUDE.md), the sibling ports' (falak 2.0.1's gates.sh):
# - the lock is checked first: a build re-vendors lib/, so a later check would pass a lib/ a build had already repaired;
# - the gate verifies and never repairs: a stale generated file or bundle fails, and stays as it was;
# - cyrius steps run one at a time (builds share lib/ and build/), so wine and qemu never run together;
# - the read-only Python and C checks run beside them, a few at once, and every one is joined before anything that benchmarks.
#   A step's order in the log is not its order in time;
# - a wine run can lose its output and still exit 0, so each target's test log must equal ELF's, and every warning counts but one: a
#   build that reads more than 128 KB of tables prints the compiler's `large static data` advisory, which the builds BIG_TABLES names
#   may print once each (ADR 006). The suites, the benches and the fuzzers run with -v, which names each build before compiling it;
# - a step whose tooling or sources are missing is SKIPped by name, never passed silently;
# - everything is written under build/ and tests/golden/; nothing is staged; no Rust is compiled or run.
#
# The oracle's long runs are not here: the truth gate in full, the presence check, probes P7 and P2 (scripts/oracle/records.py), and the
# mutants (scripts/oracle/truth_mutants.py). They depend on the oracle's files alone, so they are run when those change, and the gate
# checks in seconds that each record is of the files as they are. That keeps the whole run to minutes, here and in CI. And speed is
# measured, never gated: scripts/probes/p6_cost.py.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 2
[ $# -eq 0 ] || { echo "usage: bash scripts/gates.sh"; exit 2; }
OUT=$ROOT/build/gates
mkdir -p "$OUT"
rm -rf "$OUT/steps"
mkdir -p "$OUT/steps"
export WINEDEBUG=-all
for v in $(compgen -e); do # the gate builds what the manifest says
    case $v in CYRIUS_HOME) ;; CYRIUS_*) unset "$v" ;; esac
done
ulimit -c 0 # a crash under qemu would leave a core of about 270 MB
PY="python3 -I -B"
CORES=$(nproc)
BESIDE=$((CORES / 4 > 1 ? CORES / 4 : 1)) # how many checks run beside the cyrius chain at once

FAILED=()
SKIPPED=()
TIMES=()
T0=$(date +%s)
fail() { # fail <what> [its log]
    FAILED+=("$1")
    echo "--- FAILED: $1"
    if [ -n "${2:-}" ] && [ -s "$2" ]; then tail -15 "$2" | sed 's/^/    | /'; fi
}
skip() { SKIPPED+=("$1"); echo "=== SKIP: $1"; }
took() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.1f", b - a }'; }
# The builds that read the big tables.
BIG_TABLES="tests/parity.tcyr tests/vsop87.tcyr tests/vsop87.bcyr tests/top2013.tcyr tests/top2013.bcyr"
BIG_TABLES+=" tests/elp2000.tcyr tests/elp2000.bcyr tests/sun.tcyr tests/sun.bcyr tests/moon.tcyr tests/moon.bcyr"
BIG_TABLES+=" tests/planetary.tcyr tests/planetary.bcyr tests/logging.tcyr"
BIG_TABLES+=" tests/aberration.tcyr tests/aberration.bcyr"
BIG_TABLES+=" tests/apparent.tcyr tests/apparent.bcyr tests/accuracy.tcyr"
BIG_TABLES+=" tests/parallax.tcyr tests/physical.tcyr"
BIG_TABLES+=" tests/event.tcyr tests/event.bcyr tests/phase.tcyr tests/phase.bcyr tests/transit.tcyr tests/transit.bcyr"
BIG_TABLES+=" tests/phenomena.tcyr tests/phenomena.bcyr tests/riseset.tcyr tests/riseset.bcyr"
BIG_TABLES+=" tests/eclipse.tcyr tests/eclipse.bcyr"
BIG_TABLES+=" tests/jpl.tcyr tests/jpl_de440.tcyr tests/jpl.bcyr tests/jpl.fcyr"
BIG_TABLES+=" tests/integration.tcyr tests/documentation.tcyr docs/examples/a_day.cyr tests/buffers.tcyr tests/finite.tcyr tests/searches.tcyr"
BIG_TABLES+=" tests/orbital.tcyr tests/orbital.bcyr docs/examples/orbital.cyr"          # the bridge, on the bundles (ADR 008)
warnings() { # the warnings of a log, less the advisory of a build BIG_TABLES names, once each, as -v names it
    tr -d '\r' < "$1" | awk -v big=" $BIG_TABLES " '
        index($0, "[verbose] source: ") == 1 { src = substr($0, 19); seen = 0; next }
        tolower($0) ~ /warning/ {
            if (index($0, "warning: large static data (") == 1 && index(big, " " src " ") > 0 && !seen) { seen = 1; next }
            n++
        }
        END { print n + 0 }'
}

report() { # report <name> <want rc> <pattern that must appear> : the step's verdict, from its log, status and times
    local log=$OUT/steps/$1.out rc start end
    read -r rc start end < "$OUT/steps/$1.rc"
    echo "=== $1"
    grep -E "$3" "$log" | tail -3
    echo "--- exit $rc ($(took "$start" "$end") s)"
    TIMES+=("$(printf '%7.1f' "$(took "$start" "$end")") s  $1")
    if [ "$rc" -ne "$2" ]; then
        fail "$1 (exit $rc, want $2)" "$log"
    elif ! grep -qE "$3" "$log"; then
        fail "$1 (no verdict: nothing matches /$3/)" "$log"
    elif grep -q 'Traceback (most recent call last)' "$log"; then
        fail "$1 (a Python traceback)" "$log"
    fi
    while read -r rc; do skip "$1, in part: $rc"; done < <(grep -E '(^|: )SKIP |[1-9][0-9]* .*unverified' "$log") # what it could not look at
}
do_step() { # do_step <name> <cmd...> : run it, keeping its log, status and times
    local name=$1 start rc
    shift
    start=$(date +%s.%N)
    "$@" > "$OUT/steps/$name.out" 2>&1
    rc=$?
    echo "$rc $start $(date +%s.%N)" > "$OUT/steps/$name.rc"
}
run() { # [WANT=rc] run <name> <pattern> <cmd...>
    local name=$1 pat=$2
    shift 2
    do_step "$name" "$@"
    report "$name" "${WANT:-0}" "$pat"
}
clean() { # clean <step> : no warning in its log
    local n
    n=$(warnings "$OUT/steps/$1.out")
    [ "$n" -eq 0 ] || fail "$1 ($n warnings)" "$OUT/steps/$1.out"
}
BG=()
beside() { # beside <name> <pattern> <cmd...> : a read-only step that runs beside the chain; `join` reports it
    local name=$1
    BG+=("$name|$2")
    shift 2
    while [ "$(jobs -rp | wc -l)" -ge "$BESIDE" ]; do wait -n; done
    do_step "$name" nice -n 5 "$@" &
}
join() {
    local b
    wait
    for b in "${BG[@]}"; do report "${b%%|*}" 0 "${b#*|}"; done
    BG=()
}
lib_digest() { { find lib -type f | LC_ALL=C sort; echo cyrius.lock; } | xargs sha256sum | sha256sum; }
staged() { git diff --cached 2> /dev/null | sha256sum; } # the maintainer may have staged work; a run must not
stop_if_failed() {
    [ "${#FAILED[@]}" -eq 0 ] && return
    echo "=== stopped: $1"
    printf '=== FAILED: %s\n' "${FAILED[@]}"
    exit 1
}

echo "=== jyotish gates at $(git rev-parse --short HEAD 2> /dev/null): $(cyrius version 2>&1 | head -1), $(python3 --version)"
for tool in qemu-aarch64 wine; do
    command -v "$tool" > /dev/null || { echo "gates.sh: $tool is required (the suites run on three targets)"; exit 2; }
done

# ── 0. The lock ─────────────────────────────────────────────────────────────────────────────────────────────────────
LIB0=$(lib_digest)
STAGED0=$(staged)
run deps-locked '.' cyrius deps --locked
stop_if_failed "lib/ or cyrius.lock is not what the pin resolves, and a build would write over it"

# ── 1. The reference ────────────────────────────────────────────────────────────────────────────────────────────────
# The models and the generated tables read the publishers' own files (theories.py), so nothing here runs without them: 76 files
# at pinned hashes, fetched once by published.py --fetch, which checks every one.
if ! $PY -c 'import sys; sys.path.insert(0, "scripts/oracle"); import published as P; sys.exit(not P.have(*P.SOURCES))'; then
    fail "the published sources are missing: python3 -I -B scripts/oracle/published.py --fetch ."
    stop_if_failed "the generator, the models and the tables need them"
fi
run gen-committed '^gen --committed: .* 0 not current$' $PY scripts/oracle/gen.py --committed .
stop_if_failed "a committed generated file is stale, and writing the corpus would repair it"
run gen-write '^gen --write: ' $PY scripts/oracle/gen.py --write .
beside gen-check '^gen --check: .* 0 not current$' $PY scripts/oracle/gen.py --check .
beside gen-digests 'every digest as recorded$' $PY scripts/oracle/gen.py --digests .
beside mpfr-self '^mpfr_ref: self-checks pass' $PY scripts/oracle/mpfr_ref.py
beside mpfr-ref '^mpfr_ref --check: [1-9][0-9]* .* 0 failed' $PY scripts/oracle/mpfr_ref.py --check .
beside golden-self '^golden: self-checks pass' $PY scripts/oracle/golden.py
beside spec-facts '^spec_facts --check: [1-9][0-9]* facts .* 0 differ from the record$' $PY scripts/oracle/spec_facts.py --check .
beside constants '^constants --check: .* 0 problems$' $PY scripts/oracle/constants.py --check .
beside constants-self-test '^constants --self-test: [1-9][0-9]* digits changed, 0 missed$' $PY scripts/oracle/constants.py --self-test
beside truth-mutants '^truth_mutants --check: the record is of these files: .* 0 unexplained$' $PY scripts/oracle/truth_mutants.py --check
beside records-self-test 'ok \(' $PY scripts/oracle/records.py --self-test
beside records '^records --check: [1-9][0-9]* records, each of these files$' $PY scripts/oracle/records.py --check
beside literals-self-test 'cases pass$' $PY scripts/literals.py --self-test
beside literals '^literals --complete: .* 0 problems$' $PY scripts/literals.py --complete .
beside sky-self-test '^sky --self-test: [1-9][0-9]* cases, 0 wrong$' $PY scripts/oracle/sky.py --self-test
beside surface-self-test 'ok \(' $PY scripts/surface_parity.py --self-test
beside surface-parity '^surface parity: .* 0 problems$' $PY scripts/surface_parity.py . --complete
beside test-ledger-self-test 'ok \(' $PY scripts/rust_test_ledger.py --self-test
beside test-ledger '^rust test ledger: .* 0 problems$' $PY scripts/rust_test_ledger.py . --complete
beside upstream-self-test 'ok \(' $PY scripts/upstream_ledger.py --self-test
beside upstream-ledger '^upstream ledger: .* 0 problems' $PY scripts/upstream_ledger.py --check
beside doc-links '^doc links: [1-9][0-9]* .* 0 broken, [0-9]* names, 0 unknown$' $PY scripts/doc_links.py .
beside model-check '^model_check: .* 0 problems$' $PY scripts/oracle/model_check.py
beside published '^published --check: .* 0 differ from the record$' $PY scripts/oracle/published.py --check .
beside theories '^theories --check: 0 problems$' $PY scripts/oracle/theories.py --check .

# ── 2. The build and the bundle ─────────────────────────────────────────────────────────────────────────────────────
run build 'OK \(' cyrius build src/main.cyr build/jyotish
clean build
run scaffold-runs '^jyotish ready$' ./build/jyotish
run distlib-check '^ +2 bundle\(s\) checked' cyrius distlib --check
for b in jyotish jyotish-orbital; do
    grep -q "current: dist/$b.cyr" "$OUT/steps/distlib-check.out" || fail "distlib-check (dist/$b.cyr is not current)" "$OUT/steps/distlib-check.out"
done
# It only warns of a name that nothing defines, and a consumer would meet it at a call. The core, which is checked first, has none. The
# bridge's are the core's and falak's (ADR 008), and its example is built below, on the three bundles, without a warning.
if sed '/current: dist\/jyotish\.cyr/q' "$OUT/steps/distlib-check.out" | grep -q 'undefined'; then
    fail "distlib-check (the bundle uses a name nothing defines)" "$OUT/steps/distlib-check.out"
fi
# The bundle as a consumer takes it: included alone, built without a warning, and run on each target, with spans and without. It
# calls a function, so the run shows the bundle links and computes, not only that it compiles.
cat > "$OUT/consumer.cyr" << 'EOF'
include "dist/jyotish.cyr"

alloc_init();
#ifdef JYOTISH_LOGGING
print_num(jyotish_log_init());
println(" is the level");
#endif
var d: f64 = jyotish_normalize_degrees(-90.0);
if (d != 270.0) {
    println("the bundle computes wrongly");
    sys_exit_group(1);
}
println("jyotish bundle ready");
sys_exit_group(0);
EOF
for t in elf aarch64 pe; do
    case $t in
        elf) flag=() how=() ;;
        aarch64) flag=(--aarch64) how=(qemu-aarch64) ;;
        pe) flag=(--win) how=(wine) ;;
    esac
    for d in plain logging; do
        [ $d = plain ] && define=() || define=(-D JYOTISH_LOGGING)
        run "consumer-$t-$d-build" 'OK \(' cyrius build "${flag[@]}" "${define[@]}" build/gates/consumer.cyr "build/gates/consumer-$t-$d"
        clean "consumer-$t-$d-build"
        run "consumer-$t-$d" '^jyotish bundle ready' env JYOTISH_LOG=warn,jyotish=debug "${how[@]}" "build/gates/consumer-$t-$d"
        if [ $d = logging ] && ! tr -d '\r' < "$OUT/steps/consumer-$t-$d.out" | grep -q '^4 is the level'; then
            fail "consumer-$t-$d (JYOTISH_LOG did not reach jyotish)" "$OUT/steps/consumer-$t-$d.out"
        fi
    done
done

# The examples, on the bundle as a consumer builds them: on each target the output the model gives. One that reads the big tables may say so.
for e in docs/examples/*.expected; do
    e=$(basename "$e" .expected)
    for t in elf aarch64 pe; do
        case $t in
            elf) flag=() how=() ;;
            aarch64) flag=(--aarch64) how=(qemu-aarch64) ;;
            pe) flag=(--win) how=(wine) ;;
        esac
        run "example-$e-$t-build" 'OK \(' cyrius build -v "${flag[@]}" "docs/examples/$e.cyr" "build/gates/$e-$t"
        clean "example-$e-$t-build"
        run "example-$e-$t" '.' "${how[@]}" "build/gates/$e-$t"
        if ! diff <(tr -d '\r' < "$OUT/steps/example-$e-$t.out") "docs/examples/$e.expected" > "$OUT/steps/example-$e-$t.diff"; then
            fail "example-$e-$t (its output is not docs/examples/$e.expected)" "$OUT/steps/example-$e-$t.diff"
        fi
    done
done
run doc-code-self-test '^doc_code --self-test: 7 of 7 cases pass$' $PY scripts/doc_code.py . --self-test
run doc-code '^doc code: [1-9][0-9]* blocks, 0 problems$' $PY scripts/doc_code.py .

# ── 3. The suites: ELF, ELF --bounds, aarch64 (qemu), PE (wine) ─────────────────────────────────────────────────────
suites=$(find tests -name '*.tcyr' | wc -l)
QUIET='^note:|^ +note:|^\[verbose\] |^  stdlib( \(test\))?: '                    # the compiler's notes and -v's lines
QUIET+='|^warning: large static data \(|^  hint: [0-9]+ bytes in [0-9]+ global' # the advisory: its counts are the target's own
told() { tr -d '\r' < "$1" | grep -vE "$QUIET"; } # a log as every target must print it
for t in elf bounds aarch64 win; do
    [ $t = elf ] && flag=() || flag=("--$t")
    run "test-$t" "^$suites passed, 0 failed\$" cyrius test -v "${flag[@]}"
    log=$OUT/steps/test-$t.out
    clean "test-$t"
    # Each suite's own summary: one that asserted nothing, or whose output was lost, has none.
    n=$(tr -d '\r' < "$log" | grep -cE '^[1-9][0-9]* passed, 0 failed \([1-9][0-9]* total\)$')
    [ "$n" -eq "$suites" ] || fail "test-$t ($n of $suites suites have a clean summary)" "$log"
    if [ $t != elf ] && ! diff <(told "$OUT/steps/test-elf.out") <(told "$log") > "$OUT/steps/test-$t.diff"; then
        fail "test-$t (its output differs from ELF's)" "$OUT/steps/test-$t.diff"
    fi
done

# The suites again with the spans compiled in: every one is built, on every way out of its function, and no result changes.
run test-logging "^$suites passed, 0 failed\$" cyrius test -v -D JYOTISH_LOGGING
clean test-logging
diff <(told "$OUT/steps/test-elf.out") <(told "$OUT/steps/test-logging.out") > "$OUT/steps/test-logging.diff" \
    || fail "test-logging (its output differs from ELF's)" "$OUT/steps/test-logging.diff"

# ── 4. The probes and the correctly rounded functions, on the three targets ─────────────────────────────────────────
run probes '^probes: all pass$' bash scripts/probes/run.sh
run json '^p5_json pe: [1-9][0-9,]* documents of 16 types and [1-9][0-9,]* values, 0 differ$' $PY scripts/probes/p5_json.py
WANT=1 run cr-verify-tampered ', 1 problems \(one result tampered\)$' $PY scripts/oracle/cr_verify.py --quick --only tan --tamper tan --targets elf
# The third gate (ADR 003): the bundle's apparent places against JPL's DE440. One target serves, since the bits are the same on each.
# The bridge's two-body places too, on the bundles as a program has them, against DE440's geometric places (ADR 008).
run sky '^sky: [1-9][0-9]* places of 10 bodies and [1-9][0-9]* two-body places of 8 planets, 0 past their bounds$' $PY scripts/oracle/sky.py --check .
run hygiene '^hygiene: .* 0 failures$' bash scripts/hygiene.sh
join

# ── 5. Alone: benches, fuzzing, coverage, the audit ─────────────────────────────────────────────────────────────────
run bench '^=== [1-9][0-9]* passed, 0 failed ===$' cyrius bench -v
clean bench
run fuzz '^=== [1-9][0-9]* passed, 0 failed ===$' cyrius fuzz -v --poison=ab --bounds
clean fuzz
if grep -qE '^(public |pub )?fn jyotish_' src/*.cyr; then
    run coverage 'Functions executed' cyrius coverage --exec --min 80
else
    skip "cyrius coverage --exec --min 80 (no public fn in src/ until M1)"
fi
run audit 'ok: lint clean' cyrius audit

# ── 6. What the run must not have changed ───────────────────────────────────────────────────────────────────────────
[ "$LIB0" = "$(lib_digest)" ] || fail "lib/ or cyrius.lock changed during the run"
[ "$STAGED0" = "$(staged)" ] || fail "the run changed what is staged (the maintainer does all git)"

echo "=== step times"
printf '%s\n' "${TIMES[@]}" | sort -rn | head -12
echo "=== total $(($(date +%s) - T0)) s, ${#TIMES[@]} steps"
[ "${#SKIPPED[@]}" -eq 0 ] || printf '=== SKIPPED: %s\n' "${SKIPPED[@]}"
if [ "${#FAILED[@]}" -gt 0 ]; then
    printf '=== FAILED: %s\n' "${FAILED[@]}"
    exit 1
fi
echo "=== every gate passed"
