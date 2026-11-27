"""Save and load the player as JSON. The world itself restarts fresh on load."""

from __future__ import annotations

import json
from dataclasses import asdict, fields
from pathlib import Path

from .model import Player

VERSION = 1


def save_player(p: Player, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(p) | {"meditating": False, "effects": {}, "revived": False, "version": VERSION}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def load_player(path: Path) -> Player:
    data = json.loads(path.read_text(encoding="utf-8"))
    known = {f.name for f in fields(Player)}
    return Player(**{k: v for k, v in data.items() if k in known})
