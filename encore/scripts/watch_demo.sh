#!/usr/bin/env bash
# Keep the demo video in step with the product: rebuild it when what it shows has changed.
#
#   bash scripts/watch_demo.sh          # checks every 3 minutes; Ctrl+C stops it
#
# Every check hashes the files that change what the video shows (scripts/video/fingerprint.sh:
# the desk loop and its page, the desk cases, the corpus, the fitted desk settings, the shot list
# and the video scripts, and whether .env exists and has a TypeSafe key, never its value).
# scripts/refresh_demo.sh runs when the hash differs from the one the current video was built from
# and has stayed the same for one more check, so a burst of edits causes one rebuild. It runs at
# most once every 15 minutes and never while pytest is running. One line per check goes to
# out/demo/watch.log; the refresh itself logs to out/demo/refresh.log.
#
# WATCH_INTERVAL and WATCH_MIN_GAP (seconds) change the 3 and 15 minutes.

set -u
cd "$(dirname "$0")/.." || exit 1
source scripts/video/fingerprint.sh

INTERVAL=${WATCH_INTERVAL:-180}
MIN_GAP=${WATCH_MIN_GAP:-900}
DEMO=out/demo
LOG=$DEMO/watch.log
BUILT_FILE=$DEMO/.refresh_fingerprint   # written by refresh_demo.sh after a video was built
mkdir -p "$DEMO"

note() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

child=""     # the sleep between checks
refresh=""   # a running refresh: its own session, so everything it started can be stopped together
stop() {
    [[ -n "$child" ]] && kill "$child" 2>/dev/null
    if [[ -n "$refresh" ]]; then
        note "stopping the refresh that was running (its takes are only kept once they pass)"
        pkill -TERM -s "$refresh" 2>/dev/null
        wait "$refresh" 2>/dev/null
    fi
    note "watcher stopped"
    exit 0
}
trap stop INT TERM

note "watcher started: every ${INTERVAL}s, at most one refresh per ${MIN_GAP}s"
previous=""
last_refresh=0
while true; do
    now=$(demo_fingerprint)
    built=$(cat "$BUILT_FILE" 2>/dev/null || echo none)
    since=$(( $(date +%s) - last_refresh ))
    if [[ "$now" == "$built" ]]; then
        status="no change since the last build"
    elif [[ "$now" != "$previous" ]]; then
        status="changed (built from $built); waiting one more check for the edits to settle"
    elif pgrep -f pytest >/dev/null; then
        status="changed and settled, but pytest is running; waiting"
    elif (( last_refresh > 0 && since < MIN_GAP )); then
        status="changed and settled, but the last refresh was ${since}s ago; waiting until ${MIN_GAP}s"
    else
        note "hash $now: changed and settled; refreshing"
        last_refresh=$(date +%s)
        setsid bash scripts/refresh_demo.sh >/dev/null 2>&1 &
        refresh=$!
        wait "$refresh"
        code=$?
        refresh=""
        summary=$(grep -m1 '^Video:' "$DEMO/REFRESHED.txt" 2>/dev/null || echo "no report")
        failed=$(grep -c 'FAIL' "$DEMO/REFRESHED.txt" 2>/dev/null)
        status="refresh finished (exit $code, ${failed:-0} failed parts in REFRESHED.txt): $summary"
    fi
    note "hash $now: $status"
    previous=$now
    sleep "$INTERVAL" &
    child=$!
    wait "$child"
    child=""
done
