"""Transforme la configuration en liste d'étapes à exécuter."""
import hashlib
import json
from dataclasses import dataclass

ROLE_ORDER = ("build", "detail", "finalize")


@dataclass(frozen=True)
class Stage:
    id: str
    parent_id: str | None
    rep: int
    model_key: str
    role: str
    label: str  # chemin lisible : "haiku>sonnet>opus"


def build_plan(cfg, groups):
    """Étapes uniques, essai par essai, les parents avant les enfants."""
    for conf in cfg["configs"]:
        unknown = [m for m in conf["steps"] if m not in cfg["models"]]
        if unknown:
            raise ValueError(f"modèle inconnu dans les configurations : {', '.join(unknown)}")
    chains = [c for c in cfg["configs"] if c.get("group", 1) in groups]
    stages = {}
    for rep in range(1, cfg["reps"] + 1):
        for depth in range(max((len(c["steps"]) for c in chains), default=0)):
            for conf in chains:
                if depth >= len(conf["steps"]):
                    continue
                chain, parent_id = conf["steps"], None
                roles = conf.get("roles") or [ROLE_ORDER[min(i, len(ROLE_ORDER) - 1)] for i in range(len(chain))]
                variant = f" ({conf['variant']})" if conf.get("variant") else ""
                for i, key in enumerate(chain[: depth + 1]):
                    role = roles[i]
                    model = cfg["models"][key]
                    content = [cfg["task"], cfg["roles"][role], model["provider"], model["model"],
                               model.get("effort"), parent_id, rep]
                    stage_id = hashlib.sha256(json.dumps(content).encode()).hexdigest()[:12]
                    if i == depth:
                        stages.setdefault(stage_id, Stage(stage_id, parent_id, rep, key, role,
                                                          ">".join(chain[: i + 1]) + variant))
                    parent_id = stage_id
    return list(stages.values())
