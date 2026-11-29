"""Save and load the player as JSON. The world itself restarts fresh on load."""

from __future__ import annotations

import json
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path

from .model import Player, World

VERSION = 1
SAVE_SLOTS = 5


def slot_path(save_path: Path, slot: int) -> Path:
    return save_path.with_suffix(f".slot{slot}.json")


def slot_summary(path: Path, world: World) -> str | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        room = world.rooms[data["room"]].name if data.get("room") in world.rooms else data.get("room", "未知")
        ts = datetime.fromtimestamp(path.stat().st_mtime).strftime("%m-%d %H:%M")
        return f"{data.get('name', '无名')} · {room} · 经验 {data.get('exp', 0)} · {ts}"
    except (OSError, ValueError, KeyError):
        return None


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
