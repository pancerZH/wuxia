"""Load a world pack (a folder of TOML files) and check its references."""

from __future__ import annotations

import tomllib
from pathlib import Path

from .model import (ATTRS, DIRECTIONS, NPC, Apply, Effect, Event, Grade, Item, Lock, Move, Perform,
                    Prop, Quest, Room, Skill, Stage, Step, Topic, Weak, World, split_cmp)

WORLDS_DIR = Path(__file__).resolve().parent.parent / "worlds"
ITEM_KINDS = {"weapon", "armor", "drug", "book", "misc"}
TRAITS = {   # passive effects of enabled skills, their stages and states; values add up
    "hp_bonus": lambda v: f"气血上限 {v:+g}%",
    "neili_bonus": lambda v: f"内力上限 {v:+g}%",
    "neili_regen": lambda v: f"每回合内力 {v:+g}",
    "power": lambda v: f"招式伤害 {v:+.0%}",
    "crit": lambda v: f"出招有 {v:.0%} 的机会正中要害，伤害加五成",
    "hit": lambda v: f"命中几率 {v:+.0%}",
    "evade": lambda v: f"闪避几率 {v:+.0%}",
    "guard": lambda v: f"所受伤害 {-v:+.0%}",
    "absorb": lambda v: f"所受伤害的 {v:.0%} 由内力抵挡",
    "revive": lambda v: f"每场战斗一次，气血将尽时回复 {v:.0%} 气血",
}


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


def _topic(v) -> Topic:
    if isinstance(v, str):
        return Topic(v)
    v = dict(v)
    replies = [_topic(r) for r in v.pop("replies", [])]
    return Topic(**v, replies=replies)


def _topics(answer) -> list[Topic]:
    """An ask answer is a string, one table, or a list of tables (variants, first match wins).
    Talk lines are a list of strings and tables (each table is a line with a condition)."""
    return [_topic(v) for v in (answer if isinstance(answer, list) else [answer])]


def all_topics(n: NPC):
    """Every answer and talk line of an NPC, the replies inside them included."""
    todo = [*n.talk, *(v for vs in n.ask.values() for v in vs)]
    while todo:
        t = todo.pop()
        yield t
        todo += t.replies


def prop_topics(pr: Prop):
    """Every action answer of a room object, the replies inside them included."""
    todo = [v for vs in pr.actions.values() for v in vs]
    while todo:
        t = todo.pop()
        yield t
        todo += t.replies


def _applies(d: dict, key: str) -> list[Apply]:
    return [Apply(**x) for x in d.pop(key, [])]


def load_world(name_or_path: str = "yunxiu") -> World:
    folder = world_path(name_or_path)
    problems: list[str] = []
    meta = _read(folder, "world.toml")

    skills = {}
    for sid, d in _read(folder, "skills.toml").items():
        moves = [Move(**m) for m in d.pop("moves", [])]
        perform = None
        if (pf := d.pop("perform", None)):
            apply = _applies(pf, "apply")
            perform = Perform(**pf, apply=apply)
        stages = []
        for x in d.pop("stages", []):
            on_hit = _applies(x, "on_hit")
            on_hurt = _applies(x, "on_hurt")
            stages.append(Stage(**x, on_hit=on_hit, on_hurt=on_hurt))
        stages.sort(key=lambda x: x.level)
        if (s := _build(Skill, sid, d, problems, moves=moves, perform=perform, stages=stages,
                        on_hit=_applies(d, "on_hit"), on_hurt=_applies(d, "on_hurt"))):
            skills[sid] = s

    items = {}
    for iid, d in _read(folder, "items.toml").items():
        if (i := _build(Item, iid, d, problems, apply=_applies(d, "apply"),
                        on_hit=_applies(d, "on_hit"), on_hurt=_applies(d, "on_hurt"))):
            items[iid] = i

    npcs = {}
    for nid, d in _read(folder, "npcs.toml").items():
        moves = [Move(**m) for m in d.pop("moves", [])]
        raw_loot = d.pop("loot", [])
        loot = [(x["item"], float(x.get("chance", 1.0))) for x in raw_loot]
        loot_need = {x["item"]: x["need"] for x in raw_loot if x.get("need")}
        ask = {topic: _topics(a) for topic, a in d.pop("ask", {}).items()}
        talk = _topics(d.pop("talk", []))
        looks = _topics(d.pop("looks", []))
        weak = [Weak(**{**x, "apply": [Apply(**a) for a in x.get("apply", [])]}) for x in d.pop("weak", [])]
        if (n := _build(NPC, nid, d, problems, moves=moves, loot=loot, loot_need=loot_need,
                        ask=ask, talk=talk, looks=looks, weak=weak, on_hit=_applies(d, "on_hit"))):
            npcs[nid] = n

    rooms = {}
    for rid, d in _read(folder, "rooms.toml").items():
        locks = {k: Lock(**v) for k, v in d.pop("locks", {}).items()}
        objects = []
        for raw in d.pop("objects", []):
            raw = dict(raw)
            oid = raw.pop("id", "")
            actions = {verb: _topics(a) for verb, a in raw.pop("actions", {}).items()}
            if (pr := _build(Prop, oid, raw, problems, actions=actions)):
                objects.append(pr)
        if (r := _build(Room, rid, d, problems, locks=locks, objects=objects)):
            rooms[rid] = r

    quests = []
    for q in meta.get("quests", []):
        steps = []
        for s in q.pop("steps"):
            s = dict(s)
            raw_text = s.pop("text")
            if isinstance(raw_text, list):
                variants = _topics(raw_text)
                steps.append(Step(**s, text=variants[-1].text if variants else "", variants=variants))
            else:
                steps.append(Step(**s, text=raw_text))
        quests.append(Quest(**q, steps=steps))

    world = World(
        name=meta["name"], intro=meta.get("intro", ""),
        start=meta["start"], respawn=meta.get("respawn", meta["start"]),
        skill_types=meta["skill_types"], sects=meta.get("sects", {}),
        rooms=rooms, items=items, npcs=npcs, skills=skills,
        start_money=meta.get("start_money", 0), start_pot=meta.get("start_pot", 0),
        start_items=meta.get("start_items", []),
        grades=[Grade(**g) for g in meta.get("grades", [{"name": "入门"}])],
        quests=quests,
        effects={eid: e for eid, d in meta.get("effects", {}).items() if (e := _build(Effect, eid, d, problems))},
        events={eid: e for eid, d in meta.get("events", {}).items() if (e := _build(Event, eid, d, problems))},
        area_respawn=meta.get("area_respawn", {}),
        vars=meta.get("vars", {}),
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
        for mv in s.moves:
            if mv.type and mv.type not in s.types:
                p.append(f"skill {s.id}: move {mv.name!r} is for '{mv.type}', which the skill is not")
    for i in w.items.values():
        if i.kind not in ITEM_KINDS:
            p.append(f"item {i.id}: unknown kind '{i.kind}'")
        if i.kind == "weapon":
            need(w.skill_types, i.skill_type, f"item {i.id}", "skill type")
        if i.kind == "book":
            need(w.skills, i.skill, f"item {i.id}", "skill")
        for e in i.cures:
            need(w.effects, e, f"item {i.id}", "effect")
        for a in i.attrs:
            need(ATTRS, a, f"item {i.id}", "attribute")
    for n in w.npcs.values():
        where = f"npc {n.id}"
        if not 0 < n.chance <= 1:
            p.append(f"{where}: chance must be in (0, 1]")
        for sid in list(n.skills) + n.teaches:
            need(w.skills, sid, where, "skill")
        for sid in n.teaches:
            if sid in w.skills and n.skills.get(sid, 0) <= 0:
                p.append(f"{where}: teaches '{sid}' with level {n.skills.get(sid, 0)} (must be > 0)")
        for sid in dict.fromkeys([*n.teach_needs, *n.teach_refuse]):
            need(w.skills, sid, where, "skill")
            if sid in w.skills and sid not in n.teaches:
                p.append(f"{where}: teach condition/refuse for '{sid}', which is not in teaches")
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
        for iid, limit in n.stock.items():
            need(w.items, iid, where, "item")
            if iid not in n.sells:
                p.append(f"{where}: stock limit for '{iid}', which is not in sells")
            if limit <= 0:
                p.append(f"{where}: stock limit for '{iid}' must be positive")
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
    # conditions: every referenced thing exists, and every plain flag / var is set somewhere
    all_t = ([*(v for n in w.npcs.values() for v in all_topics(n)),
              *(v for r in w.rooms.values() for pr in r.objects for v in prop_topics(pr))])
    set_flags = {f for v in all_t for f in v.sets} | {f for e in w.events.values() for f in e.sets}
    known_vars = set(w.vars) | {k for v in all_t for k in v.changes} | {k for e in w.events.values() for k in e.changes}
    kinds = {"item": w.items, "has": w.items, "sect": w.sects, "skill": w.skills, "kill": w.npcs,
             "event": w.events}

    def conds(where: str, items: list[str]):
        for c in items:
            body = c.lstrip("!")
            lhs, op, rhs = split_cmp(body)
            if op:
                try:
                    int(rhs)
                except ValueError:
                    p.append(f"{where}: non-integer bound in condition '{c}'")
                    continue
                kind, _, arg = lhs.partition(":")
                if lhs in ("money", "exp", "pot"):
                    continue
                if kind == "attr":
                    need(ATTRS, arg, where, "attribute in condition")
                elif kind == "skill":
                    need(w.skills, arg, where, "skill in condition")
                elif kind == "has":
                    need(w.items, arg, where, "item in condition")
                elif kind == "var":
                    if not arg or arg not in known_vars:
                        p.append(f"{where}: var '{arg}' in condition '{c}' is never set")
                else:
                    p.append(f"{where}: unknown numeric condition '{c}'")
                continue
            kind, _, arg = body.partition(":")
            if kind in ("attr", "var"):
                p.append(f"{where}: condition '{c}' needs a comparison (e.g. >=10)")
            elif kind in kinds:
                need(kinds[kind], arg, where, f"{kind} in condition")
            elif kind == "ask":
                npc, _, topic = arg.partition(":")
                if npc not in w.npcs or topic not in w.npcs[npc].ask:
                    p.append(f"{where}: condition asks about unknown topic '{arg}'")
            elif body not in set_flags:
                p.append(f"{where}: flag '{c}' is never set")

    def check_topics(todo: list[tuple[str, Topic, bool]], can_fight: bool = False):
        while todo:
            where, v, reply = todo.pop()
            todo += [(f"{where} reply {r.label!r}", r, True) for r in v.replies]
            conds(where, v.need)
            if v.fight and not can_fight:
                p.append(f"{where}: fight requires dialogue with a fightable NPC")
            if reply and not v.label:
                p.append(f"{where}: a reply needs a label")
            for iid in v.gives:
                need(w.items, iid, where, "item")
                if iid in w.items and not w.items[iid].unique:
                    p.append(f"{where}: gives '{iid}', which is not unique")
            for iid in v.takes:
                need(w.items, iid, where, "item")
                if not any(c == f"has:{iid}" or c.startswith(f"has:{iid}>") or c.startswith(f"has:{iid}==")
                           for c in v.need):
                    p.append(f"{where}: takes '{iid}' without needing 'has:{iid}'")
            if v.cost < 0:
                p.append(f"{where}: negative cost {v.cost}")
            elif v.cost > 0:
                if not any(c.startswith(("money>=", "money>", "money==")) for c in v.need):
                    p.append(f"{where}: cost {v.cost} without needing 'money>={v.cost}'")
            for sid in v.grants:
                need(w.skills, sid, where, "skill")

    for i in w.items.values():
        if i.need:
            conds(f"item {i.id} need", i.need)
            if i.kind != "book":
                p.append(f"item {i.id}: need is only supported on books")
    for n in w.npcs.values():
        conds(f"npc {n.id}", n.need)
        conds(f"npc {n.id} away", n.away)
        conds(f"npc {n.id} teach_need", n.teach_need)
        for sid, need_cond in n.teach_needs.items():
            conds(f"npc {n.id} teach_needs {sid}", need_cond)
        for item, need_cond in n.loot_need.items():
            conds(f"npc {n.id} loot {item}", need_cond)
        if not 0 <= n.flee_at < 1:
            p.append(f"npc {n.id}: flee_at must be in [0, 1)")
        if n.once and any(chance < 1 for _, chance in n.loot):    # one fight, so one roll
            p.append(f"npc {n.id}: appears once, so its loot must be certain")
        for wk in n.weak:
            conds(f"npc {n.id} weak", wk.need)
        for look in n.looks:
            conds(f"npc {n.id} looks", look.need)
        check_topics([(f"npc {n.id} talk", v, False) for v in n.talk])
        check_topics([(f"npc {n.id} topic {t}", v, False) for t, vs in n.ask.items() for v in vs], n.can_fight)
    for r in w.rooms.values():
        for d, lock in r.locks.items():
            if d not in r.exits:
                p.append(f"room {r.id}: lock on missing exit '{d}'")
            conds(f"room {r.id} lock {d}", lock.need)
            conds(f"room {r.id} lock {d} open_after", lock.open_after)
        seen_props: set[str] = set()
        for pr in r.objects:
            where = f"room {r.id} object {pr.id or '(missing id)'}"
            if not pr.id:
                p.append(f"{where}: needs an id")
            elif pr.id in seen_props:
                p.append(f"{where}: duplicate object id in room {r.id}")
            seen_props.add(pr.id)
            conds(where, pr.need)
            conds(f"{where} away", pr.away)
            check_topics([(f"{where} action {verb}", v, False) for verb, vs in pr.actions.items() for v in vs])
    for e in w.events.values():
        where = f"event {e.id}"
        need(w.rooms, e.room, where, "room")
        if e.on not in ("enter", "meditate", "won"):
            p.append(f"{where}: unknown trigger '{e.on}'")
        for iid in e.gives:
            need(w.items, iid, where, "item")
        conds(where, e.need)
    for q in w.quests:
        conds(f"quest {q.id}", q.start)
        for s in q.steps:
            conds(f"quest {q.id}", s.done)
            for v in s.variants:
                conds(f"quest {q.id}", v.need)
    def traits(where: str, names):
        for t in names:
            if t not in TRAITS:
                p.append(f"{where}: unknown trait '{t}'")

    def applies(where: str, items: list[Apply]):
        for ap in items:
            need(w.effects, ap.effect, where, "effect")

    for s in w.skills.values():
        if not 0 <= s.grade < len(w.grades):
            p.append(f"skill {s.id}: grade {s.grade} out of range")
        traits(f"skill {s.id}", [*s.traits, *(t for st in s.stages for t in st.traits)])
        applies(f"skill {s.id}", [*s.on_hit, *s.on_hurt,
                                  *(ap for st in s.stages for ap in (*st.on_hit, *st.on_hurt)),
                                  *(s.perform.apply if s.perform else [])])
        if s.perform and s.perform.scale_effect:
            need(w.effects, s.perform.scale_effect, f"skill {s.id} perform", "effect")
    for n in w.npcs.values():
        applies(f"npc {n.id}", [*n.on_hit, *(ap for wk in n.weak for ap in wk.apply)])
    for e in w.effects.values():
        traits(f"effect {e.id}", e.traits)
    for i in w.items.values():
        traits(f"item {i.id}", i.traits)
        applies(f"item {i.id}", [*i.apply, *i.on_hit, *i.on_hurt])

    need(w.rooms, w.start, "world", "start room")
    need(w.rooms, w.respawn, "world", "respawn room")
    areas = {r.area for r in w.rooms.values()}
    for area, rid in w.area_respawn.items():
        need(w.rooms, rid, f"area_respawn {area}", "room")
        if area not in areas:
            p.append(f"area_respawn: no room is in area '{area}'")
    for iid in w.start_items:
        need(w.items, iid, "world", "start item")
    return p
