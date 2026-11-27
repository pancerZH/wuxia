"""Shared fixtures: a fresh game in the bundled world with fixed attributes and seed."""

from __future__ import annotations

import random

from wuxia.engine import Game, load_world, new_player
from wuxia.engine.skills import refresh

WORLD = load_world()
ATTRS = {"str": 17, "con": 17, "dex": 17, "int": 17}


def make_game(seed: int = 0, room: str = "", **player) -> Game:
    p = new_player(WORLD, "测试", ATTRS)
    for k, v in player.items():
        setattr(p, k, v)
    refresh(WORLD, p)
    if "hp" not in player:
        p.hp = p.max_hp
    if room:
        p.room = room
    return Game(WORLD, p, rng=random.Random(seed))


def texts(msgs) -> str:
    return "\n".join(m.text for m in msgs)


def mob(g: Game, npc_id: str):
    return next(m for m in g.mobs.values() if m.npc.id == npc_id and m.alive)
