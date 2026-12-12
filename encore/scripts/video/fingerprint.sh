# Shared by scripts/refresh_demo.sh and scripts/watch_demo.sh (sourced, run from the project folder).
# Fingerprints of the files that change what the demo video shows. Nothing secret is ever printed:
# for .env only whether it exists and whether it has a non-empty TYPESAFE_API_KEY line counts.

has_typesafe_key() {
    [[ -f .env ]] && grep -Eq '^[[:space:]]*(export[[:space:]]+)?TYPESAFE_API_KEY[[:space:]]*=[[:space:]]*["'\'']?[^[:space:]"'\''#]' .env
}

demo_files() {
    local files=(
        encore/handover.py encore/matcher.py encore/sop.py encore/deskrun.py encore/executor.py
        desk/index.html desk/desk.js desk/desk.css
        docs/video_shots.json scripts/make_video.py scripts/record_desk.py
    )
    printf '%s\n' "${files[@]}"
    find encore/web desk/data corpus eval scripts/video -type f \
        \( -path 'encore/web/*' -o -path 'desk/data/*.json' -o -path 'corpus/*.json' \
           -o -path 'eval/fitted_desk_*.json' -o -path 'scripts/video/*' \) \
        -not -name '*.pyc' -not -path '*/__pycache__/*' 2>/dev/null
}

demo_fingerprint() {
    {
        demo_files | sort -u | while read -r f; do
            [[ -f "$f" ]] && sha1sum "$f"
        done
        [[ -e .env ]] && echo ".env exists" || echo ".env missing"
        has_typesafe_key && echo "typesafe key set" || echo "typesafe key not set"
    } | sha1sum | cut -c1-12
}

second_task_fingerprint() {
    {
        for f in encore/wf544.py encore/companion.py; do [[ -f "$f" ]] && sha1sum "$f"; done
        find ../webapp-mockup webapp-mockup -type f -not -path '*/node_modules/*' 2>/dev/null | sort | while read -r f; do
            sha1sum "$f"
        done
    } | sha1sum | cut -c1-12
}
