#!/bin/bash
# Campagne de nuit : s'arrête d'elle-même à 3 h 15, puis juge et rapport.
cd "$(dirname "$0")"
END=$(date -d "2026-12-17 03:15" +%s)
ONLY_A=(--only haiku --only sonnet --only opus --only "haiku>sonnet>opus" --only "haiku>sonnet>opus (B)")
[ -d "$HOME/.config/bench3d/agy/.config" ] && ONLY_A+=(--only gemini)

bench() {  # fichier de configuration, puis options de `run`
    local config=$1 left=$((END - $(date +%s)))
    shift
    if [ "$left" -gt 600 ]; then
        timeout -s TERM "$left" python3 -m bench3d --config "$config" run --max-weekly 0.92 "$@"
    fi
    python3 -m bench3d report
}

bench bench-r1.toml --group 4             # polissage (essai 1 de la campagne 1 déjà fait)
python3 -m bench3d judge
bench bench-r1.toml --group 3             # leviers : vérificateur, efforts
python3 -m bench3d judge
bench bench.toml "${ONLY_A[@]}"           # essai 2 de la campagne 1
bench bench-r1.toml --group 2             # autres enchaînements
timeout 1200 python3 -m bench3d judge
python3 -m bench3d report
tablette -p AgentTest3D -l ok "Campagne de nuit terminée." || true
