"""Save and load the player as JSON. The world itself restarts fresh on load."""

from __future__ import annotations

import json
from dataclasses import asdict, fields
from pathlib import Path

from .model import Player, World

VERSION = 1
SAVE_SLOTS = 5


def slot_path(save_path: Path, slot: int) -> Path:
    return save_path.with_suffix(f".slot{slot}.json")


def played_label(seconds: int) -> str:
    """How long a save has been played, e.g. 已玩 2小时05分."""
    h, m = divmod(seconds // 60, 60)
    return f"已玩 {h}小时{m:02d}分" if h else f"已玩 {m}分钟"


def slot_summary(path: Path, world: World) -> str | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        room = world.rooms[data["room"]].name if data.get("room") in world.rooms else data.get("room", "未知")
        return f"{data.get('name', '无名')} · {room} · {played_label(data.get('played', 0))}"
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
