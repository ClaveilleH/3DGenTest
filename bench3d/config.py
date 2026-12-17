import tomllib
from pathlib import Path

from . import brief


def load(path):
    """Charge le TOML ; les chemins sont relatifs à son dossier."""
    path = Path(path).resolve()
    with open(path, "rb") as handle:
        cfg = tomllib.load(handle)
    base = path.parent

    def text(name):
        content = (base / name).read_text().strip().replace("{minutes}", str(cfg["timeout_min"]))
        return content.replace("{brief}", brief.text())

    cfg["task"] = text(cfg["task"])
    cfg["roles"] = {role: text(name) for role, name in cfg["roles"].items()}
    cfg["runs_dir"] = base / cfg["runs_dir"]
    return cfg
