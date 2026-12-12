#!/usr/bin/env bash
# Re-record the demo takes and rebuild out/demo/final.mp4 from them.
#
#   bash scripts/refresh_demo.sh                    # judge: jev if .env has a TYPESAFE_API_KEY, else stub, else scripted
#   DEMO_JUDGES="stub scripted" bash scripts/refresh_demo.sh   # try these judges, in this order
#
# 1. The four desk scenes are recorded one by one into out/demo/.refresh/. A scene is tried with
#    each judge in order (jev -> stub -> scripted) until one take passes; the passing take replaces
#    the one in out/demo/. If no judge passes, the previous take is kept and REFRESHED.txt says so.
# 2. The second-task takes (task 544, record_demo.py, scripted answers) are recorded again only if
#    encore/wf544.py, encore/companion.py or the webapp mockup changed since the last refresh.
# 3. The video is built to out/demo/final.next.mp4 with check frames and moved over final.mp4 only
#    if the build worked. Otherwise the previous final.mp4 stays.
# 4. out/demo/REFRESHED.txt: when, which judge, the length, which scenes passed.
#
# The key in .env is only checked for being there and not empty; it is never printed.
# Waits while a pytest run is going on before it starts a browser. One refresh at a time.

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
ROOT=$(pwd)
DEMO=out/demo
STAGE=$DEMO/.refresh
LOG=$DEMO/refresh.log
REPORT=$DEMO/REFRESHED.txt
SCENES=(handover lookalike stop quiet)
SCENE_TIMEOUT=${DEMO_SCENE_TIMEOUT:-420}   # seconds for one take, so a hung browser cannot stall the refresh

mkdir -p "$DEMO"
exec 9>"$DEMO/.refresh.lock"
if ! flock -n 9; then
    echo "another refresh is running; not starting a second one" >&2
    exit 75
fi
cleanup() { rm -rf "$STAGE"; }
trap cleanup EXIT
trap 'echo "refresh interrupted" >&2; exit 130' INT TERM

say() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }

# The files whose change makes the refresh worth doing; the watcher compares the same fingerprint.
source scripts/video/fingerprint.sh
START_FINGERPRINT=$(demo_fingerprint)

wait_for_pytest() {
    local waited=0
    while pgrep -f pytest >/dev/null; do
        (( waited % 60 == 0 )) && say "a pytest run is going on; waiting before starting a browser"
        sleep 10
        waited=$((waited + 10))
    done
}

# ------------------------------------------------------------------ judges

if [[ -n "${DEMO_JUDGES:-}" ]]; then
    read -r -a JUDGES <<<"$DEMO_JUDGES"
    JUDGE_NOTE="judges given in DEMO_JUDGES"
elif has_typesafe_key; then
    JUDGES=(jev stub scripted)
    JUDGE_NOTE="TYPESAFE_API_KEY found in .env"
elif [[ -f .env ]] && grep -Eq '^[[:space:]]*OPENAI_API_KEY[[:space:]]*=[[:space:]]*[^[:space:]#]' .env \
        && [[ -f eval/fitted_desk_openai.json ]]; then
    JUDGES=(openai stub scripted)  # a real model, once its settings were fitted on the tune split
    JUDGE_NOTE="OPENAI_API_KEY found in .env and fitted settings exist"
else
    JUDGES=(stub scripted)
    JUDGE_NOTE="no model key in .env"
fi
say "refresh started; judges in order: ${JUDGES[*]} ($JUDGE_NOTE)"

# ------------------------------------------------------------------ desk scenes

take_ok() {  # the take in $STAGE for scene $1 passed: its timeline says ok and the video is there
    local scene=$1
    [[ -s "$STAGE/desk_$scene.mp4" && -s "$STAGE/desk_$scene.json" ]] || return 1
    uv run python -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get("ok") else 1)' "$STAGE/desk_$scene.json"
}

declare -A RESULT
for scene in "${SCENES[@]}"; do
    RESULT[$scene]=""
    for judge in "${JUDGES[@]}"; do
        rm -rf "$STAGE"
        mkdir -p "$STAGE"
        wait_for_pytest
        say "recording desk scene $scene with judge $judge"
        timeout --foreground --signal=INT --kill-after=30 "$SCENE_TIMEOUT" \
            uv run python scripts/record_desk.py --scene "$scene" --judge "$judge" --out "$STAGE" >>"$LOG" 2>&1
        code=$?
        if [[ $code -eq 0 ]] && take_ok "$scene"; then
            for ext in mp4 webm png json; do
                [[ -f "$STAGE/desk_$scene.$ext" ]] && mv -f "$STAGE/desk_$scene.$ext" "$DEMO/desk_$scene.$ext"
            done
            RESULT[$scene]="PASS  judge $judge"
            say "scene $scene passed with judge $judge"
            break
        fi
        say "scene $scene did not pass with judge $judge (exit $code)"
    done
    if [[ -z "${RESULT[$scene]}" ]]; then
        previous="no previous take"
        if [[ -f "$DEMO/desk_$scene.json" ]]; then
            previous="previous take kept: judge $(uv run python -c 'import json,sys; print(json.load(open(sys.argv[1])).get("judge"))' "$DEMO/desk_$scene.json"), recorded $(date -r "$DEMO/desk_$scene.json" '+%Y-%m-%d %H:%M')"
        fi
        RESULT[$scene]="FAIL  with every judge (${JUDGES[*]}); $previous"
    fi
done

# ------------------------------------------------------------------ second task

SECOND_HASH_FILE=$DEMO/.second_task.sha
second_hash=$(second_task_fingerprint)
if [[ ! -f "$SECOND_HASH_FILE" ]]; then
    echo "$second_hash" >"$SECOND_HASH_FILE"
    SECOND="not recorded again: first refresh, the current files are taken as the baseline"
elif [[ "$(cat "$SECOND_HASH_FILE")" == "$second_hash" ]]; then
    SECOND="not recorded again: wf544.py, companion.py and the webapp mockup are unchanged"
else
    rm -rf "$STAGE"
    mkdir -p "$STAGE"
    wait_for_pytest
    say "second task changed; recording its scenes (scripted answers)"
    timeout --foreground --signal=INT --kill-after=30 $((SCENE_TIMEOUT * 3)) \
        uv run python scripts/record_demo.py --scene all --out "$STAGE" >>"$LOG" 2>&1
    code=$?
    if [[ $code -eq 0 && -s "$STAGE/main.mp4" ]]; then
        for f in "$STAGE"/*.mp4 "$STAGE"/*.webm "$STAGE"/*.png; do
            [[ -f "$f" ]] && mv -f "$f" "$DEMO/"
        done
        echo "$second_hash" >"$SECOND_HASH_FILE"
        SECOND="PASS  recorded again (the files changed); check that the catalog shot's seconds in docs/video_shots.json still fit"
    else
        SECOND="FAIL  recording failed (exit $code); previous takes kept"
    fi
fi
say "second task: $SECOND"

# ------------------------------------------------------------------ the cut

wait_for_pytest
say "building the video"
rm -f "$DEMO/final.next.mp4"
if uv run python scripts/make_video.py --frames --output "$DEMO/final.next.mp4" >>"$LOG" 2>&1 && [[ -s "$DEMO/final.next.mp4" ]]; then
    mv -f "$DEMO/final.next.mp4" "$DEMO/final.mp4"
    seconds=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$DEMO/final.mp4")
    VIDEO="$DEMO/final.mp4  $(awk -v s="$seconds" 'BEGIN { printf "%d:%04.1f (%.1f s)", int(s / 60), s - 60 * int(s / 60), s }'), frames in $DEMO/frames"
    BUILT=yes
else
    rm -f "$DEMO/final.next.mp4"
    VIDEO="BUILD FAILED, previous $DEMO/final.mp4 kept; see $LOG"
    BUILT=no
fi
say "video: $VIDEO"

# ------------------------------------------------------------------ report

used=$(for s in "${SCENES[@]}"; do [[ ${RESULT[$s]} == PASS* ]] && echo "${RESULT[$s]##*judge }"; done | sort -u | paste -sd, -)
{
    echo "Refreshed: $(date '+%Y-%m-%d %H:%M:%S %Z')"
    echo "Judge: ${used:-none passed} (tried in order: ${JUDGES[*]}; $JUDGE_NOTE)"
    echo "Video: $VIDEO"
    echo "Desk scenes:"
    for s in "${SCENES[@]}"; do printf '  %-10s %s\n' "$s" "${RESULT[$s]}"; done
    echo "Second task: $SECOND"
    echo "Log: $LOG"
} >"$REPORT"
cat "$REPORT"

if [[ $BUILT == yes ]]; then
    echo "$START_FINGERPRINT" >"$DEMO/.refresh_fingerprint"   # what this video was built from (the watcher reads it)
    exit 0
fi
exit 1
