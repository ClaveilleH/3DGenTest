# Rue en 3D

## Astra 6.3 max et Opus 5.6 high

Le [comparateur](index.html) ouvre ces deux rendus sur le même point de vue. Les deux scènes réussissent tous les contrôles automatiques, y compris ceux de l’export GLB.

| Configuration | Durée de génération | Tokens avec cache | Ressemblance | Finition | Fichiers |
|---|---:|---:|---:|---:|---|
| Astra 6.3 max | 24 min 33 s | 5 684 544 | 9/10 | 8/10 | [GLB](astra-max/scene.glb) · [Blender](astra-max/scene.py) |
| Opus 5.6 high | 12 min 31 s | 1 124 635 | 8/10 | 7/10 | [GLB](opus-5.6-high/scene.glb) · [Blender](opus-5.6-high/scene.py) |

Chaque configuration a fait l’objet d’un seul essai. Opus 5.5 a évalué chaque scène séparément à l’aveugle en deux passes. Les notes peuvent varier d’environ un demi-point.

Le banc estime le coût d’Opus 5.6 high à 3,06 $ en équivalent API, plus 0,09 $ pour le juge. Pour Astra, seul le coût du juge est disponible (0,06 $). Codex Duo a généré le script Astra en dehors du conteneur. Le banc a rendu les deux scènes avec Blender 4.5.9 dans Docker.

![Rue avec Astra 6.3 max](astra-max/1_start.png)

![Rue avec Opus 5.6 high](opus-5.6-high/1_start.png)

## Astra 6.3 high

[Modèle GLB](astra/scene.glb) · [Script Blender 4.5](astra/scene.py)

![Vue de la rue avec Astra](astra/1_start.png)

## Sol

[Modèle GLB](sol/scene.glb) · [Script Blender 4.5](sol/scene.py)

![Vue de la rue avec Sol](sol/1_start.png)

## Neon

[Modèle GLB](neon/scene.glb) · [Script Blender 4.5](neon/scene.py)

![Vue de la rue avec Neon](neon/1_start.png)
