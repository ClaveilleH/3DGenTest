# Banc de test de génération 3D

Des modèles, seuls ou enchaînés, écrivent un script Blender pour la même scène (une rue,
`docs/cahier-des-charges.md`). Le banc mesure conformité, temps, tokens et coût, puis tu notes
les rendus à l'aveugle.
Détails : `docs/specs/2026-12-16-banc-3d.md`.

## Préparation (une fois)

Il faut Docker, Blender, `claude` connecté et, pour Gemini, `agy`.

    python3 -m bench3d build        # image des conteneurs
    python3 -m bench3d login agy    # connexion Gemini propre au banc

Pour une campagne sans surveillance, crée un jeton Claude longue durée avec
`claude setup-token` et colle-le dans `~/.config/bench3d/claude_token` (droits 600).
Sans lui, le banc copie ton jeton courant sans son jeton de renouvellement, et attend
quand il lui reste moins de 45 minutes de validité.

## Usage

    python3 -m bench3d plan                 # étapes de la campagne 1
    python3 -m bench3d run                  # lance ou reprend
    python3 -m bench3d stop                 # ou Ctrl-C
    python3 -m bench3d status
    python3 -m bench3d gallery              # http://127.0.0.1:8750

Options : `--group 2` (campagne 2 ; `--group 1 --group 2` pour les deux),
`--only haiku --only "haiku>sonnet>opus"` (avec leurs étapes parentes), `run --retry`
(relance les échecs, qui sortent alors du taux de réussite). Autre fichier de configuration : `--config smoke.toml` avant la commande.

Les modèles, les enchaînements, le nombre d'essais et les tarifs sont dans `bench.toml`.
Le cahier des charges et ses contrôles sont dans `bench3d/brief.py` ;
`docs/cahier-des-charges.md` en est la copie à relire (un test vérifie qu'elle est à jour).
Modifier la demande ou une consigne relance les étapes concernées. Modifier `render.py`
(caméras, lumière) ne relance rien : repartir d'un `runs_dir` vide pour rester comparable.

Pour qu'une campagne survive à la fermeture du terminal :

    systemd-run --user --unit=bench3d --working-directory="$PWD" --setenv=PATH="$PATH" python3 -m bench3d run

## Essai court et tests

    python3 -m bench3d --config smoke.toml run --only haiku   # quelques centimes
    python3 -m unittest

## Pour un agent

Voir `docs/lancer-des-tests.md` (lancer des tests à partir d'une simple demande) et `AGENTS.md`.
