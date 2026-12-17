"""Juge visuel IA, à l'aveugle : indicatif, en complément de la note humaine."""
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from .adapters import ADAPTERS
from .pricing import cost

MODEL, EFFORT = "claude-opus-5-5", "medium"
VIEWS = ("1_start", "3_sidewalk", "5_shopfront")
CRITERIA = ("resemblance", "finish")
PROMPT = """You are judging 3D street scenes made for an online video game. All of them follow the same brief.
In the current directory, `images/<code>_<view>.jpg` shows each scene from three fixed cameras.
The scene codes, in the order to review them, are: {codes}.
Open every image. Then rate every scene from 1 to 10 on:
- resemblance: are the objects recognisable and believable (cars, trees, benches, shopfronts, windows)?
- finish: proportions, joins, trim, materials, absence of glitches.
Use the whole scale and compare the scenes with each other: 3 is crude boxes and spheres, 8 is ready to ship in a
stylised game. Write `notes.json`:
{{"S01": {{"resemblance": 6, "finish": 5, "comment": "one short sentence in French"}}, ...}}"""


def merge(passes, codes):
    """Moyenne des passes ; ce qui est illisible ou hors liste est ignoré."""
    found = {}
    for text in passes:
        try:
            notes = json.loads(text)
        except ValueError:
            continue
        for code, note in notes.items():
            if code in codes and isinstance(note, dict) and all(
                    isinstance(note.get(c), (int, float)) for c in CRITERIA):
                found.setdefault(codes[code], []).append(note)
    out = {}
    for stage, notes in found.items():
        out[stage] = {c: sum(n[c] for n in notes) / len(notes) for c in CRITERIA}
        out[stage]["comment"] = next((n["comment"] for n in notes if n.get("comment")), "")
    return out


def load(runs_dir):
    path = runs_dir / "judge.json"
    return json.loads(path.read_text()) if path.is_file() else {"verdicts": {}, "cost": 0}


def run(cfg, ledger, box, auth_dir):
    """Note toutes les scènes terminées (deux passes, ordres opposés), dans un conteneur vierge."""
    done = {a["stage_id"]: Path(a["dir"]) / "render" / "thumb" for a in ledger.attempts()
            if a["status"] == "done" and a["role"] != "layout"}
    ordered = sorted(done, key=lambda s: hashlib.sha256(b"judge" + s.encode()).hexdigest())
    if not ordered:
        return
    codes = {f"S{i + 1:02}": stage for i, stage in enumerate(ordered)}
    adapter = ADAPTERS["claude"]
    passes, spent = [], load(cfg["runs_dir"])["cost"]
    for sequence in (list(codes), list(codes)[::-1]):
        with tempfile.TemporaryDirectory(dir=cfg["runs_dir"]) as tmp:
            root = Path(tmp) / f"judge-{len(passes)}"
            work, log, home = root / "work", root / "log", root / "home"
            (work / "images").mkdir(parents=True)
            log.mkdir()
            for code, stage in codes.items():
                for view in VIEWS:
                    source = done[stage] / f"{view}.jpg"
                    if source.is_file():
                        shutil.copy(source, work / "images" / f"{code}_{view}.jpg")
            argv, stdin = adapter.argv(MODEL, EFFORT, PROMPT.format(codes=", ".join(sequence)))
            env, mounts = adapter.prepare_home(home, auth_dir, 900)
            code, _ = box.agent_run(work=work, log=log, stdin=stdin, argv=argv, home=home, mounts=mounts,
                                    binary=adapter.binary, timeout=900, env=env)
            result = adapter.parse((log / "stdout").read_text(errors="replace"), "", code)
            spent += cost(result.usage, cfg["prices"]) or 0
            notes = work / "notes.json"
            passes.append(notes.read_text() if notes.is_file() else "")
    verdicts = merge(passes, codes)
    (cfg["runs_dir"] / "judge.json").write_text(json.dumps({"verdicts": verdicts, "cost": spent}))
    print(f"juge : {len(verdicts)}/{len(codes)} scènes notées, coût cumulé {spent:.2f} $")
