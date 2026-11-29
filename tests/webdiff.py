"""Record what the Python engine does, so web/test/replay.mjs can check the JS port step by step.

A trace is a starting player, a seed for the shared generator (Mulberry, the same as the JS
Rng) and every command or tick with the messages it produced, plus full snapshots of the game
state now and then. Steps come from the scripted Bot or from a monkey that picks random but
sensible actions from whatever the current room offers.
"""

from __future__ import annotations

import copy
import random
import tempfile
from dataclasses import asdict
from pathlib import Path

from wuxia.engine import Game
from wuxia.engine.combat import usable_performs
from wuxia.engine.model import DIRECTIONS, Player

M32 = 0xFFFFFFFF
SNAPSHOT_EVERY = 20


class Mulberry:
    """mulberry32 with the three calls the engine makes; web/js/engine/py.js has the twin."""

    def __init__(self, seed: int):
        self.state = seed & M32

    def random(self) -> float:
        self.state = a = (self.state + 0x6D2B79F5) & M32
        t = ((a ^ (a >> 15)) * (a | 1)) & M32
        t = ((t + (((t ^ (t >> 7)) * (t | 61)) & M32)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296

    def randint(self, a: int, b: int) -> int:
        return a + int(self.random() * (b - a + 1))

    def choice(self, items):
        return items[int(self.random() * len(items))]


def snapshot(g: Game) -> dict:
    """Keep in step with snapshot() in web/test/replay.mjs."""
    return copy.deepcopy({
        "player": asdict(g.player),
        "fighting": list(g.fighting), "held": g.held,
        "training": list(g.training) if g.training else None,
        "choice": [g.choice[0], g.choice[1], [r.label for r in g.choice[2]]] if g.choice else None,
        "progress": g.progress, "last_room": g.last_room, "med_gain": g.med_gain, "med_idle": g.med_idle,
        "ground": {k: v for k, v in g.ground.items() if v},
        "mobs": {iid: [m.alive, m.hp, m.neili, m.room, m.respawn_in, m.effects, m.cooldowns, m.stun, m.revived]
                 for iid, m in g.mobs.items()},
    })


class Recorder:
    """Wraps a game's do/tick so every call lands in the trace."""

    def __init__(self, name: str, world_name: str, player: Player, seed: int):
        self.save_dir = tempfile.TemporaryDirectory()
        start = copy.deepcopy(player)
        self.trace = {"name": name, "world": world_name, "seed": seed, "player": asdict(start),
                      "steps": [], "snapshots": {}}
        self.seed = seed
        self.game: Game | None = None

    def start(self, world) -> Game:
        g = Game(world, Player(**copy.deepcopy(self.trace["player"])), Mulberry(self.seed),
                 Path(self.save_dir.name) / "save.json")
        self.trace["snapshots"]["-1"] = snapshot(g)
        do, tick = g.do, g.tick

        def rec(kind, line, out):
            steps = self.trace["steps"]
            steps.append([kind, line, [[m.text, m.kind] for m in out]])
            if len(steps) % SNAPSHOT_EVERY == 0:
                self.trace["snapshots"][str(len(steps) - 1)] = snapshot(g)
            return out

        g.do = lambda line: rec("do", line, do(line))
        g.tick = lambda: rec("tick", None, tick())
        self.game = g
        return g

    def finish(self) -> dict:
        self.trace["snapshots"][str(len(self.trace["steps"]) - 1)] = snapshot(self.game)
        self.save_dir.cleanup()
        return self.trace


# ---------- the monkey ----------

GARBAGE = ["", "xyzzy", "constructor", "看 toString", "问", "问 谁 什么", "答 9", "学", "练 不存在", "去往 天边",
           "买 金子", "卖", "绝招", "激发 剑法 none", "存档 7", "读档 3", "存档 2", "读档 2", "打开", "调查", "?"]


def monkey_line(g: Game, r: random.Random) -> str | None:
    """One action a curious player might take here; None means let a tick pass."""
    w, p = g.world, g.player
    opts: list[tuple[float, str | None]] = [(2.0, None)]
    if g.fighting:
        opts += [(6.0, None), (2.0, "动手" if g.held else "perform"), (0.6, "逃跑")]
        drugs = [i for i in p.inventory if w.items[i].kind == "drug"]
        if drugs and p.hp < p.max_hp * 0.5:
            opts.append((3.0, f"eat {r.choice(drugs)}"))
        if len(g.fighting) > 1:
            opts.append((1.0, f"kill {r.choice(g.fighting)}"))
        if usable_performs(g):
            opts.append((1.0, f"perform {r.choice(usable_performs(g)).id}"))
    else:
        for d in g.exits():
            opts.append((2.0, r.choice([f"go {d}", DIRECTIONS[d], d])))
        for m in g.mobs_here():
            n = m.npc
            topics = g.topics(m)
            for t in topics:
                fresh = f"ask:{n.id}:{t}" not in p.flags
                opts.append((4.0 if fresh else 0.7, f"ask {m.iid} {t}"))
            if n.talk:
                opts.append((0.7, f"talk {m.iid}"))
            opts.append((0.4, f"look {r.choice([m.iid, m.name])}"))
            if n.can_fight:
                opts.append((1.2 if not n.once else 0.6, f"kill {m.iid}"))
            if n.master and p.sect != n.sect:
                opts.append((1.5, f"apprentice {m.iid}"))
            for sid in n.teaches:
                opts.append((1.0, f"learn {sid} {r.choice([1, 5, 20])}"))
                opts.append((0.2, f"learn {sid} auto"))
            for iid in n.sells:
                opts.append((0.3, f"buy {iid} {r.choice([1, 3])}"))
            if n.sells:
                opts += [(0.3, "list")] + [(0.3, f"sell {i}") for i in p.inventory]
        for i, _ in enumerate(g.replies(), 1):
            opts.append((6.0, f"reply {i}"))
        for pr in g.props_here():
            for verb in g.prop_verbs(pr):
                opts.append((3.0, f"inspect {pr.id} {verb}"))
            opts.append((0.3, f"look {pr.name}"))
        if g.ground_here():
            opts.append((3.0, "get all"))
        for iid, n in p.inventory.items():
            it = w.items[iid]
            if it.kind in ("weapon", "armor"):
                opts.append((0.8, f"wield {iid}" if iid not in (p.weapon, p.armor) else f"unwield {iid}"))
            if it.kind == "drug" and (p.hp < p.max_hp or it.attrs):
                opts.append((0.5, f"eat {iid}"))
            if it.kind == "book":
                opts += [(0.8, f"read {iid} {r.choice([1, 10])}"), (0.2, f"read {iid} auto")]
            if it.money:
                opts.append((1.0, f"open {iid} {n}"))
            opts.append((0.05, f"drop {iid}"))
        for sid in p.skills:
            s = w.skills[sid]
            if s.basic:
                continue
            for t in s.types:
                if p.enabled.get(t) != sid:
                    opts.append((0.6, f"enable {t} {sid}"))
            if sid in p.enabled.values():
                opts += [(0.6, f"practice {sid} {r.choice([1, 10])}"), (0.15, f"practice {sid} auto")]
            if s.perform and s.perform.self_only:
                opts.append((0.2, f"perform {sid}"))
        opts += [(0.8, "meditate"), (0.3, "stop"), (0.8, f"goto {r.choice(p.visited)}"),
                 (0.4, "look"), (0.2, "score"), (0.2, "skills"), (0.2, "quests"), (0.2, "i"),
                 (0.1, "enable"), (0.05, "help"), (0.4, r.choice(GARBAGE))]
        if g.training or p.meditating:
            opts.append((8.0, None))
    total = sum(wt for wt, _ in opts)
    x = r.random() * total
    for wt, line in opts:
        x -= wt
        if x < 0:
            return line
    return None


def monkey_trace(name: str, world, world_name: str, player: Player, seed: int, steps: int) -> dict:
    rec = Recorder(name, world_name, player, seed)
    g = rec.start(world)
    r = random.Random(seed)
    for _ in range(steps):
        line = monkey_line(g, r)
        if line is None:
            g.tick()
        else:
            g.do(line)
    return rec.finish()
