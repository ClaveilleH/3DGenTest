# Résultats de la campagne de nuit (2026-12-17)

1 essai par configuration, sauf Haiku seul (2). Équivalents API. Le juge IA (Opus, à l'aveugle)
varie d'environ ±0,5 point : un écart de moins d'un point n'est pas un résultat. La conformité au
cahier des charges est à ~100 % partout : seuls coût, temps et aspect départagent. Gemini non testé.

| Configuration | Conf. | Coût $ | Tokens | Min | Juge ressembl./finition |
|---|---|---|---|---|---|
| haiku (2 essais) | 99 % | 0,47 | 1,33 M | 9,1 | 2,8 / 2,3 |
| haiku-low | 100 % | 0,38 | 0,92 M | 7,2 | 3 / 3 |
| haiku-high | 100 % | 0,57 | 1,76 M | 10,6 | 3 / 2 |
| sonnet | 100 % | 0,72 | 0,43 M | 5,4 | 7 / 7 |
| sonnet-low | 100 % | 0,45 | 0,13 M | 3,8 | 3 / 3 |
| opus | 100 % | 1,33 | 0,70 M | 6,3 | 5 / 5 |
| opus-low | 100 % | 2,05 | 0,64 M | 8,8 | 8 / 9 |
| haiku>sonnet | 100 % | 1,20 | 2,08 M | 14,9 | 6,5 / 6 |
| haiku>sonnet (B) | 100 % | 0,70 | 1,02 M | 7,5 | 6 / 5 |
| haiku>sonnet (P) | 100 % | 1,60 | 2,57 M | 17,2 | 7,5 / 7,5 |
| haiku>opus-low (P) | 100 % | 0,98 | 1,81 M | 11,9 | 5 / 4 |
| haiku>sonnet>opus | 100 % | 1,79 | 2,61 M | 16,5 | 6,5 / 6 |
| haiku>sonnet>opus (B) | 100 % | 1,22 | 1,49 M | 9,0 | 6 / 5,5 |
| sonnet>sonnet (P) | 100 % | 1,70 | 1,56 M | 12,2 | 9 / 8 |
| haiku-low>haiku-low (V) | 100 % | 0,38 | 0,92 M | 7,2 | 3 / 3 |

## Conclusions

- **Sonnet seul (effort moyen)** : meilleur rapport qualité/coût, 0,72 $, 5,4 min.
- **Haiku** consomme 1 à 1,5 M tokens (surtout de la réflexion) pour des scènes pauvres (~3/10) :
  bon marché au token, pas à la scène. L'effort bas ou haut n'y change rien.
- **Chaîner Haiku→Sonnet** n'économise rien (1,20 $ contre 0,72 $).
- **Étape finale Opus** quasi inutile : conserve 99,8–100 % de la scène pour ~0,5 $ de plus.
- **Meilleure qualité** : sonnet>sonnet (P), note ~9/8 pour 1,70 $ (≈ 2,4× Sonnet seul).
- **Sonnet effort bas** : tokens ÷3 mais note 3/3, fausse économie.
- **(V)** : la vérification n'a rien trouvé à corriger, donc aucun effet.
- Hypothèse : Sonnet seul par défaut, plus une passe de polissage Sonnet pour les scènes
  importantes.

## À faire ensuite

Répéter sonnet, sonnet>sonnet (P) et opus-low 3 à 5 fois ; limiter le nombre d'aperçus ;
« meilleur de N » ; planificateur/exécutant ; tester Gemini (`login agy`) et un second juge.
