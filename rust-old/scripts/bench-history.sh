#!/usr/bin/env bash
set -euo pipefail

# bench-history.sh — Run criterion benchmarks, append CSV, generate markdown
#
# Usage:
#   ./scripts/bench-history.sh           # Full run (100 samples)
#   BENCH_SAMPLES=10 ./scripts/bench-history.sh  # Quick CI run

SAMPLES="${BENCH_SAMPLES:-100}"
CSV="bench-history.csv"
MD="BENCHMARKS.md"
COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo "unknown")
# Uncommitted changes are not what HEAD measures: label them as such.
if [ "$COMMIT" != "unknown" ] && ! git diff --quiet HEAD -- 2>/dev/null; then
    COMMIT="${COMMIT}-dirty"
fi
BRANCH=$(git branch --show-current 2>/dev/null || echo "unknown")
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

echo "Running benchmarks (samples=$SAMPLES, commit=$COMMIT)..."
BENCH_OUTPUT=$(cargo bench --all-features --bench benchmarks -- --sample-size "$SAMPLES" 2>&1) || true

# Initialize CSV if needed
if [ ! -f "$CSV" ]; then
    echo "timestamp,commit,branch,benchmark,time_ns,unit" > "$CSV"
fi

# Parse criterion output
# Format: "benchmark_name   time:   [low mid high]"
# Or wrapped: "benchmark_name\n                        time:   [low mid high]"
parse_benchmarks() {
    local current_name=""
    while IFS= read -r line; do
        # Line with "Benchmarking <name>" — capture name
        if echo "$line" | grep -qP '^Benchmarking [a-zA-Z]' && ! echo "$line" | grep -q "Warming\|Collecting\|Analyzing"; then
            current_name=$(echo "$line" | sed 's/^Benchmarking //' | xargs)
        fi

        # Line with "time:" — extract mid value
        if echo "$line" | grep -qP 'time:\s+\['; then
            local bracket=$(echo "$line" | grep -oP '\[\K[^\]]+')
            local mid=$(echo "$bracket" | awk '{print $3}')
            local unit=$(echo "$bracket" | awk '{print $4}')

            # Normalize to nanoseconds (awk is always present; `bc` is not,
            # and silently falling back left µs values in the ns column).
            local ns
            ns=$(awk -v v="$mid" -v u="$unit" 'BEGIN {
                f = (u == "ps") ? 0.001 : (u == "ns") ? 1 : (u == "µs" || u == "us") ? 1e3 \
                  : (u == "ms") ? 1e6 : (u == "s") ? 1e9 : -1
                if (f < 0) exit 1
                printf "%.4f", v * f
            }') || ns=""

            if [ -n "$current_name" ] && [ -n "$ns" ]; then
                echo "$TIMESTAMP,$COMMIT,$BRANCH,$current_name,$ns,$unit"
            fi
            current_name=""
        fi
    done
}

# Append to CSV
NEW_ROWS=$(echo "$BENCH_OUTPUT" | parse_benchmarks)
if [ -n "$NEW_ROWS" ]; then
    echo "$NEW_ROWS" >> "$CSV"
    ROW_COUNT=$(echo "$NEW_ROWS" | wc -l)
    echo "Appended $ROW_COUNT benchmark results to $CSV"
else
    echo "Warning: No benchmark results parsed from output"
    echo "--- Raw output (last 20 lines) ---"
    echo "$BENCH_OUTPUT" | tail -20
fi

# Generate markdown table
{
    echo "# Benchmarks"
    echo ""
    echo "> Last run: $TIMESTAMP | Commit: \`$COMMIT\` | Branch: \`$BRANCH\` | Samples: $SAMPLES"
    echo ""
    echo "| Benchmark | Time | Unit |"
    echo "|-----------|------|------|"

    if [ -n "$NEW_ROWS" ]; then
        echo "$NEW_ROWS" | while IFS=, read -r ts co br name time_ns unit; do
            # Human-readable display
            display=$(awk -v t="$time_ns" 'BEGIN {
                if (t < 1e3) printf "%.1f ns", t
                else if (t < 1e6) printf "%.2f µs", t / 1e3
                else if (t < 1e9) printf "%.2f ms", t / 1e6
                else printf "%.2f s", t / 1e9
            }')
            echo "| \`$name\` | $display | $unit |"
        done
    fi
} > "$MD"

echo "Generated $MD"
echo "Done."
