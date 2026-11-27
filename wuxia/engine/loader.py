"""Load a world pack (a folder of TOML files) and check its references."""

from __future__ import annotations

import tomllib
from pathlib import Path

from .model import DIRECTIONS, NPC, Item, Move, Perform, Room, Skill, World

WORLDS_DIR = Path(__file__).resolve().parent.parent / "worlds"
ITEM_KINDS = {"weapon", "armor", "drug", "book", "misc"}


class WorldError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


def world_path(name_or_path: str) -> Path:
    path = Path(name_or_path)
    return path if path.is_dir() else WORLDS_DIR / name_or_path


def _read(folder: Path, name: str) -> dict:
    with open(folder / name, "rb") as f:
        return tomllib.load(f)


def _build(cls, id_: str, data: dict, problems: list[str], **extra):
    try:
        return cls(id=id_, **data, **extra)
    except TypeError as e:
        problems.append(f"{cls.__name__} {id_}: {e}")
        return None


def load_world(name_or_path: str = "yunxiu") -> World:
    folder = world_path(name_or_path)
    problems: list[str] = []
    meta = _read(folder, "world.toml")

    skills = {}
    for sid, d in _read(folder, "skills.toml").items():
        moves = [Move(**m) for m in d.pop("moves", [])]
        perform = Perform(**d.pop("perform")) if "perform" in d else None
        if (s := _build(Skill, sid, d, problems, moves=moves, perform=perform)):
            skills[sid] = s

    items = {iid: i for iid, d in _read(folder, "items.toml").items()
             if (i := _build(Item, iid, d, problems))}

    npcs = {}
    for nid, d in _read(folder, "npcs.toml").items():
        moves = [Move(**m) for m in d.pop("moves", [])]
        loot = [(x["item"], float(x.get("chance", 1.0))) for x in d.pop("loot", [])]
        if (n := _build(NPC, nid, d, problems, moves=moves, loot=loot)):
            npcs[nid] = n

    rooms = {rid: r for rid, d in _read(folder, "rooms.toml").items()
             if (r := _build(Room, rid, d, problems))}

    world = World(
        name=meta["name"], intro=meta.get("intro", ""),
        start=meta["start"], respawn=meta.get("respawn", meta["start"]),
        skill_types=meta["skill_types"], sects=meta.get("sects", {}),
        rooms=rooms, items=items, npcs=npcs, skills=skills,
        start_money=meta.get("start_money", 0), start_pot=meta.get("start_pot", 0),
        start_items=meta.get("start_items", []),
    )
    problems += check_world(world)
    if problems:
        raise WorldError(problems)
    return world


def check_world(w: World) -> list[str]:
    """Return a list of dangling references and inconsistencies."""
    p: list[str] = []

    def need(table: dict, key: str, where: str, what: str):
        if key and key not in table:
            p.append(f"{where}: unknown {what} '{key}'")

    for t in w.skill_types:
        basics = [s.id for s in w.skills.values() if s.basic and t in s.types]
        if len(basics) != 1:
            p.append(f"skill type '{t}' needs exactly one basic skill, has {basics}")
    for s in w.skills.values():
        for t in s.types:
            need(w.skill_types, t, f"skill {s.id}", "skill type")
    for i in w.items.values():
        if i.kind not in ITEM_KINDS:
            p.append(f"item {i.id}: unknown kind '{i.kind}'")
        if i.kind == "weapon":
            need(w.skill_types, i.skill_type, f"item {i.id}", "skill type")
        if i.kind == "book":
            need(w.skills, i.skill, f"item {i.id}", "skill")
    for n in w.npcs.values():
        where = f"npc {n.id}"
        for sid in list(n.skills) + n.teaches:
            need(w.skills, sid, where, "skill")
        for t, sid in n.enabled.items():
            need(w.skill_types, t, where, "skill type")
            need(w.skills, sid, where, "skill")
            if sid in w.skills and t not in w.skills[sid].types:
                p.append(f"{where}: skill '{sid}' cannot be enabled as '{t}'")
        for iid in [n.weapon, n.armor, n.requires_item, n.gift, *n.sells, *(x for x, _ in n.loot)]:
            need(w.items, iid, where, "item")
        need(w.sects, n.sect, where, "sect")
        for iid in n.sells:
            if iid in w.items and w.items[iid].unique:
                p.append(f"{where}: sells unique item '{iid}'")
    for r in w.rooms.values():
        where = f"room {r.id}"
        for d, dest in r.exits.items():
            if d not in DIRECTIONS:
                p.append(f"{where}: unknown direction '{d}'")
            need(w.rooms, dest, where, "exit room")
        for nid in r.npcs:
            need(w.npcs, nid, where, "npc")
        for iid in r.items:
            need(w.items, iid, where, "item")
    need(w.rooms, w.start, "world", "start room")
    need(w.rooms, w.respawn, "world", "respawn room")
    for iid in w.start_items:
        need(w.items, iid, "world", "start item")
    return p
