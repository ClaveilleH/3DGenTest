"""Rapport HTML en un seul fichier : galerie à l'aveugle, puis résultats à la demande."""
import base64
import hashlib
import html
import json
import time
from pathlib import Path

from . import gallery
from .pricing import KINDS, cost


def _secret_scene(ledger, prices, stage_id, last, done):
    steps = [last]
    while steps[-1]["parent_id"] in done:
        steps.append(done[steps[-1]["parent_id"]])
    costs = [cost(s["usage"], prices) or 0 for s in steps]
    score = last["stats"].get("score", {})
    return {"label": last["label"], "rep": last["rep"], "cost": sum(costs),
            "duration": sum(s["duration"] or 0 for s in steps),
            "tokens": sum(u.get(k, 0) for s in steps for u in s["usage"] for k in KINDS),
            "score": score.get("total"), "failed": score.get("failed", []),
            "triangles": last["stats"].get("triangles"), "retained": last["stats"].get("retained")}


def collect(ledger, prices, stages, verdicts):
    attempts = ledger.attempts()
    done = {a["stage_id"]: a for a in attempts if a["status"] == "done"}
    scenes, steps, groups, tokens = [], {}, {}, {}
    for stage_id, last in done.items():
        info = _secret_scene(ledger, prices, stage_id, last, done)
        groups.setdefault(info["label"], []).append(info)
        row = tokens.setdefault(info["label"], {k: 0 for k in (*KINDS, "thinking")})
        chain = [last]
        while chain[-1]["parent_id"] in done:
            chain.append(done[chain[-1]["parent_id"]])
        for step in chain:
            for usage in step["usage"]:
                for kind in row:
                    row[kind] += usage.get(kind, 0)
        parent = done.get(last["parent_id"])
        if parent and info["score"] is not None:
            steps.setdefault(info["label"], []).append(
                (info["score"] - parent["stats"].get("score", {}).get("total", 0),
                 cost(last["usage"], prices) or 0, info["retained"]))
        if last["role"] == "layout":
            continue  # ne construit qu'une partie : pas comparable à l'œil
        thumbs = Path(last["dir"]) / "render" / "thumb"
        scenes.append({"id": stage_id, "secret": info, "judge": verdicts.get(stage_id),
                       "images": sorted(thumbs.glob("*.jpg")), "glb": Path(last["dir"]) / "render" / "scene.glb"})
    scenes.sort(key=lambda s: hashlib.sha256(s["id"].encode()).hexdigest())
    for index, scene in enumerate(scenes):
        scene["code"] = f"{index + 1:02}"

    def mean(values):
        values = [v for v in values if v is not None]
        return sum(values) / len(values) if values else None

    rows = gallery.results(ledger, prices, stages)
    for row in rows:
        judged = [s["judge"] for s in scenes if s["secret"]["label"] == row["label"] and s["judge"]]
        row["judge_resemblance"] = mean([j["resemblance"] for j in judged])
        row["judge_finish"] = mean([j["finish"] for j in judged])
    return {
        "scenes": scenes,
        "rows": rows,
        "steps": [{"label": label, "score_gain": mean([g for g, _, _ in v]), "added_cost": mean([c for _, c, _ in v]),
                   "retained": mean([r for _, _, r in v]), "runs": len(v)} for label, v in sorted(steps.items())],
        "best_of": [{"label": label, "n": len(v), "score": max(i["score"] or 0 for i in v),
                     "cost": sum(i["cost"] for i in v), "single_score": mean([i["score"] for i in v]),
                     "single_cost": mean([i["cost"] for i in v])}
                    for label, v in sorted(groups.items()) if len(v) > 1],
        "tokens": [{"label": label, **{k: v / len(groups[label]) for k, v in row.items()}}
                   for label, row in sorted(tokens.items())],
        "states": {s: sum(1 for x in stages if ledger.state(x.id) == s) for s in ("done", "failed", "pending", "blocked")},
    }


def _data_uri(path, kind):
    return f"data:{kind};base64," + base64.b64encode(path.read_bytes()).decode()


def render(data, viewers=(), conclusions=""):
    template = (Path(__file__).parent / "report.html").read_text()
    secret = {"rows": data["rows"], "steps": data["steps"], "best_of": data["best_of"], "tokens": data["tokens"],
              "scenes": {s["code"]: {**s["secret"], "judge": s["judge"]} for s in data["scenes"]}}
    cards = ""
    for scene in data["scenes"]:
        images = "".join(f'<img loading="lazy" alt="vue" src="{_data_uri(p, "image/jpeg")}">' for p in scene["images"])
        link = f'<a href="3d/{scene["code"]}.html" target="_blank">Voir en 3D</a>' if scene["code"] in viewers else ""
        cards += (f'<article class="scene" data-code="{scene["code"]}"><header><h3>Scène {scene["code"]}</h3>'
                  f'{link}<button class="reveal">Révéler</button></header><div class="answer" hidden></div>'
                  f'<div class="views">{images}</div><div class="rate"></div></article>')
    states = data["states"]
    summary = (f"{len(data['scenes'])} scènes à comparer · {states['done']} étapes réussies, "
               f"{states['failed']} échecs, {states['pending'] + states['blocked']} non faites · "
               f"généré le {time.strftime('%d/%m à %H:%M')}")
    blob = base64.b64encode(json.dumps(secret).encode()).decode()
    return (template.replace("__SUMMARY__", html.escape(summary)).replace("__CARDS__", cards)
            .replace("__SECRET__", blob).replace("__CONCLUSIONS__", conclusions))


VIEWER = """<!doctype html><meta charset="utf-8"><title>Scène {code}</title>
<style>body{{margin:0;background:#9fb4d6}}model-viewer{{width:100vw;height:100vh}}
p{{position:fixed;left:1rem;top:0;font:14px system-ui}}</style>
<p>Scène {code} — glisser pour tourner, molette pour zoomer</p>
<model-viewer camera-controls exposure="0.9" camera-orbit="-60deg 60deg 75m" max-camera-orbit="auto auto 200m"
 camera-target="0m 3m 0m" min-field-of-view="10deg" src="{glb}"></model-viewer>
<script type="module">{library}</script>"""


def build(cfg, ledger, stages, verdicts):
    """Écrit runs/report/index.html et, si la bibliothèque est là, une page 3D par scène."""
    out = cfg["runs_dir"] / "report"
    out.mkdir(parents=True, exist_ok=True)
    data = collect(ledger, cfg["prices"], stages, verdicts)
    viewers = []
    library = Path(__file__).parent / "vendor" / "model-viewer.min.js"
    if library.is_file():
        (out / "3d").mkdir(exist_ok=True)
        code = library.read_text()
        for scene in data["scenes"]:
            if scene["glb"].is_file():
                page = VIEWER.format(code=scene["code"], glb=_data_uri(scene["glb"], "model/gltf-binary"),
                                     library=code)
                (out / "3d" / f"{scene['code']}.html").write_text(page)
                viewers.append(scene["code"])
    notes = cfg["runs_dir"] / "conclusions.html"  # analyse rédigée après la campagne
    conclusions = notes.read_text() if notes.is_file() else ""
    (out / "index.html").write_text(render(data, viewers, conclusions))
    return out / "index.html"
