# Lancer des tests avec ce banc (guide pour un agent)

Ce document est écrit pour un agent de code à qui l'utilisateur dit, par exemple :
« lance des tests avec haiku puis sonnet sur la scène de rue ». Lis-le en entier, puis exécute.
Contexte du banc : `README.md`. Conception : `docs/specs/2026-12-16-banc-3d.md`.
Résultats déjà obtenus : `docs/resultats-campagne-1.md`.

## Ce que fait le banc

Un ou plusieurs modèles écrivent un script Blender pour la même scène (une rue, cahier des
charges dans `docs/cahier-des-charges.md`), dans un conteneur Docker isolé. Le banc mesure
conformité (contrôles automatiques), temps, tokens et coût (équivalent API), et produit des
rendus. Une **configuration** est une chaîne de modèles : `["haiku"]` = Haiku seul ;
`["haiku", "sonnet", "opus"]` = Haiku écrit, Sonnet complète, Opus finalise.
Dans les sorties, une chaîne s'écrit `haiku>sonnet>opus`, avec un suffixe de variante
éventuel : `haiku>sonnet (P)`.

## Avant de lancer : coût et accord

Un essai coûte de 0,3 à 2 $ (équivalent API) et dure 4 à 17 minutes **par scène**. Une campagne
complète, c'est des dizaines d'essais, donc plusieurs heures. Avant de lancer :

1. Montre à l'utilisateur la sortie de `plan` (nombre d'étapes) et une estimation de coût
   (voir « Ordres de grandeur ») et attends son accord, sauf s'il a déjà donné un budget.
2. Fais d'abord l'essai court (`smoke.toml`) si c'est la première fois sur cette machine.

## Prérequis (vérifie, ne suppose pas)

- `docker`, `blender`, `python3` (3.11+) dans le PATH ; `claude` connecté.
- Image des conteneurs : `python3 -m bench3d build` (une fois).
- Gemini (`provider = "agy"`) : l'utilisateur doit avoir fait `python3 -m bench3d login agy`
  (interactif : demande-lui de taper `! python3 -m bench3d login agy`). Sans ça, ne pas inclure
  de configuration Gemini.
- Jeton Claude : pour plus d'une heure de campagne, il faut `~/.config/bench3d/claude_token`
  (créé par `claude setup-token`, droits 600). Sinon le banc attend quand le jeton courant a
  moins de 45 min de validité.
- Vérification rapide : `python3 -m unittest` (103 tests, ~50 s, sans appel de modèle payant).

## Recette : de la demande aux commandes

Les configurations testées sont **toutes déclarées dans un fichier TOML**. `--only` ne sait
que choisir parmi celles qui y figurent.

### Cas 1 : la configuration demandée existe déjà dans `bench.toml`

Les modèles prédéfinis : `haiku`, `sonnet`, `opus` (effort moyen), `haiku-low`, `haiku-high`,
`sonnet-low`, `opus-low`, `gemini`. Les configurations (groupes 1 à 4) sont listées par :

    python3 -m bench3d plan --group 1 --group 2 --group 3 --group 4

Lancer seulement celles voulues (avec leurs étapes parentes) :

    python3 -m bench3d plan --only "haiku>sonnet"
    python3 -m bench3d run  --only "haiku>sonnet"

### Cas 2 : une nouvelle combinaison ou un nouveau modèle

Ne modifie pas `bench.toml` (les résultats existants y sont indexés par contenu, mais mieux vaut
ne pas y toucher). Copie-le :

    cp bench.toml mon-test.toml

puis dans `mon-test.toml` :

1. Change `runs_dir` (ex. `"runs-mon-test"`) pour ne pas mélanger avec la campagne existante.
   `reps` = nombre d'essais par configuration (1 pour tâter, 3 à 5 pour conclure : le juge et
   les modèles sont bruités).
2. Ajoute le modèle s'il n'existe pas :

       [models.sonnet-high]
       provider = "claude"            # "claude" ou "agy" (Gemini)
       model = "claude-sonnet-5-5"
       effort = "high"                # low | medium | high

   et son tarif s'il manque (`[prices.<identifiant du modèle>]`, $ par million de tokens ; le
   nom du tarif est le début de l'identifiant : `gemini-4-hydrogen` couvre
   `gemini-4-hydrogen-medium`). Sans tarif, le coût s'affiche vide.
3. Déclare la configuration (supprime les autres blocs `[[configs]]` ou utilise `--only`) :

       [[configs]]
       steps = ["haiku", "sonnet"]    # chaîne de modèles, dans l'ordre
       group = 1

   Rôles par étape (optionnel, `roles = [...]`, même longueur que `steps`) : `build`, `detail`,
   `finalize` (défaut, dans cet ordre), `layout`, `details`, `check`, `polish`. Variantes
   déjà utilisées : **B** = `layout, details, finalize` ; **V** = `build, check` (le modèle reçoit
   la liste des contrôles ratés) ; **P** = `build, polish` (2ᵉ étape = apparence seulement).
   Ajoute `variant = "B"` pour que le nom l'affiche.

Puis : `python3 -m bench3d --config mon-test.toml plan` et `... run`.
(`--config` va **avant** la commande.)

### Lancement

    systemd-run --user --unit=bench3d --working-directory="$PWD" --setenv=PATH="$PATH" \
      python3 -m bench3d --config mon-test.toml run

ou `python3 -m bench3d ... run` en tâche de fond de ton harnais. Une seule exécution à la fois par
`runs_dir` (verrou). Reprise automatique : relancer la même commande saute les étapes faites.
Utile : `--max-weekly 0.92` (arrêt à 92 % du quota hebdomadaire Claude), `--retry` (relance les
échecs).

### Suivi et arrêt

    python3 -m bench3d --config mon-test.toml status   # état, essai, coût par étape
    python3 -m bench3d --config mon-test.toml stop

Ne tue jamais les conteneurs à la main : `stop` ou Ctrl-C s'en charge.

### Résultats

    python3 -m bench3d --config mon-test.toml judge    # juge IA à l'aveugle (coûte des tokens Opus)
    python3 -m bench3d --config mon-test.toml report   # écrit <runs_dir>/report/index.html

`report` marche sans `judge` (pas de colonnes « juge IA »). Le rapport est **à l'aveugle** : les
scènes sont anonymes tant qu'on ne clique pas « Tout révéler ». Pour un affichage direct, injecte
`document.getElementById("all").click();` à la fin du dernier `<script>` du `index.html`.
Pour répondre à l'utilisateur, résume dans le chat : par configuration, réussites, conformité,
coût, tokens, durée, et note du juge, plus le chemin du rapport. La galerie de notation manuelle
est `python3 -m bench3d gallery` (http://127.0.0.1:8750), seulement si l'utilisateur veut noter.

Les chiffres sont dans `<runs_dir>/ledger.db` (SQLite) ; les sorties de chaque étape
(script, rendus, journaux) dans `<runs_dir>/stages/<id>/`. `runs*/` est ignoré par git.

## Ordres de grandeur (campagne 1, 1 scène par essai)

| Configuration | Coût | Durée |
|---|---|---|
| haiku | 0,3–0,6 $ | 7–10 min |
| sonnet | 0,7 $ | 5 min |
| opus | 1,3 $ | 6 min |
| haiku>sonnet>opus | 1,8 $ | 17 min |
| sonnet>sonnet (P) | 1,7 $ | 12 min |

Estimation d'une campagne : somme des coûts × `reps`. Le coût est un équivalent API, pas ce que
débite l'abonnement.

## Pièges

- Modifier la demande (`prompts/`, `brief.py`) ou un rôle **relance les étapes concernées** :
  les identifiants d'étape dépendent du contenu. Modifier `render.py` (caméras, lumière) ne
  relance rien : repars d'un `runs_dir` vide pour rester comparable.
- Un seul essai par configuration ne prouve rien : le juge IA varie d'environ ±0,5 point, et la
  conformité est à ~100 % pour presque tout le monde. Dis-le à l'utilisateur quand tu conclus.
- Ne commite pas `runs*/` ni de jeton. N'écris pas le contenu de `~/.config/bench3d/`.
- Gemini n'a jamais été testé de bout en bout (login non fait lors de la première campagne).

## Exemples de demandes et réponse attendue

- « Teste sonnet-high seul, 3 essais » → cas 2 : `[models.sonnet-high]`, `reps = 3`, une
  `[[configs]]` `steps = ["sonnet-high"]`, `plan`, estimation (~0,9 $ × 3), accord, `run`,
  `judge`, `report`, résumé.
- « Compare sonnet et opus-low » → cas 1 : `--only sonnet --only opus-low` (ajoute `reps` via
  une copie du TOML si plus d'un essai est voulu).
- « Un essai rapide pour vérifier que tout marche » →
  `python3 -m bench3d --config smoke.toml run --only haiku` (quelques centimes).
