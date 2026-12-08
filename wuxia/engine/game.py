"""Game state and the general commands (moving, looking, items, talking, trading, saving)."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .commands import COMMANDS, DIR_ALIASES, HELP, PASSIVE, command, parse, split_count
from .loader import TRAITS
from .model import ATTRS, DIRECTIONS, Item, Mob, Player, Prop, Skill, Step, Topic, World, split_cmp
from .save import SAVE_SLOTS, load_player, save_player, slot_path
from .text import said, speech

_CMP = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
}


@dataclass
class Msg:
    text: str
    kind: str = "info"   # info / room / say / combat / gain / warn / dim


def roll_attrs(rng: random.Random) -> dict[str, int]:
    return {a: rng.randint(12, 22) for a in ATTRS}


def new_player(world: World, name: str, attrs: dict[str, int]) -> Player:
    p = Player(name=name, attrs=dict(attrs), hp=1, max_hp=1, room=world.start,
               money=world.start_money, pot=world.start_pot,
               inventory=dict(Counter(world.start_items)), visited=[world.start])
    skills.refresh(world, p)
    p.hp, p.jing = p.max_hp, p.max_jing
    return p


def spawn(world: World, npc_id: str, iid: str, room: str) -> Mob:
    n = world.npcs[npc_id]
    return Mob(name=n.name, attrs=dict(n.attrs), hp=n.hp, max_hp=n.hp,
               neili=n.neili, max_neili=n.neili, skills=dict(n.skills),
               enabled=dict(n.enabled), weapon=n.weapon, armor=n.armor,
               iid=iid, npc=n, room=room)


class Game:
    def __init__(self, world: World, player: Player, rng: random.Random | None = None,
                 save_path: Path | None = None):
        self.world = world
        self.rng = rng or random.Random()
        self.save_path = save_path
        self.out: list[Msg] = []
        self.reload(player)

    def reload(self, player: Player) -> None:
        """Reset the world around `player` (used on startup and when loading a save slot)."""
        world = self.world
        self.player = player
        self.mobs: dict[str, Mob] = {}
        seen: Counter[str] = Counter()
        for room in world.rooms.values():
            for nid in room.npcs:
                seen[nid] += 1
                iid = f"{nid}#{seen[nid]}"
                self.mobs[iid] = m = spawn(world, nid, iid, room.id)
                if m.npc.chance < 1 and self.rng.random() >= m.npc.chance:   # not around yet
                    m.alive, m.respawn_in = False, m.npc.respawn
        for iid in player.inventory:        # saves from before unique items were tracked
            if world.items[iid].unique and iid not in player.obtained:
                player.obtained.append(iid)
        self.ground: dict[str, dict[str, int]] = {   # a unique item already found is not put back
            rid: dict(Counter(i for i in r.items if i not in player.obtained))
            for rid, r in world.rooms.items()}
        self.fighting: list[str] = []      # iids of mobs fighting the player
        self.held = False                  # a story fight waits for the player's first blow
        if not player.visited:             # saves from before visits were kept: what is in reach
            player.visited = list(self.reachable(player.room))
        self.last_room = player.room       # where fleeing runs back to
        self.med_gain = 0
        self.med_idle = False      # this sitting began full at the cap: it lasts until the player acts
        self.training: tuple[str, str] | None = None   # ("learn"|"read"|"practice", skill_or_item_id)
        self.train_teacher = ""                        # iid of the teacher when auto-learning
        self.progress = self.quest_progress()
        self.choice: tuple[str, str, list[Topic]] | None = None   # ("mob"|"prop", ref, replies) waiting for an answer

    # ---------- entry points ----------

    def do(self, line: str) -> list[Msg]:
        """Run one command line and return what the player sees."""
        self.out = []
        verb, args = parse(line)
        if verb is None:
            self.say("什么？输入「帮助」查看可用的命令。", "warn")
        else:
            if self.player.meditating and verb not in PASSIVE:
                skills.stop_meditation(self)
            if self.training and verb not in PASSIVE:
                skills.stop_training(self)
            COMMANDS[verb](self, args)
        self._visit()
        self._quest_news()
        return self._flush()

    def tick(self) -> list[Msg]:
        """Advance the world by one beat (one second in the UI)."""
        self.out = []
        p = self.player
        p.played += 1
        if self.fighting:
            if not self.held:
                combat.run_round(self)
        else:
            combat.clear_effects(p)
            p.hp = min(p.max_hp, p.hp + max(1, p.max_hp // 25))
            p.jing = min(p.max_jing, p.jing + max(1, p.max_jing // skills.JING_REGEN))
        if p.meditating:
            skills.meditate_tick(self)
        for actor in [p, *self.mobs.values()]:
            actor.cooldowns = {k: v - 1 for k, v in actor.cooldowns.items() if v > 1}
        if (regen := skills.neili_regen(self.world, p)):
            p.neili = max(0, min(p.max_neili, p.neili + regen))
        if self.training and not self.fighting:
            skills.train_tick(self)
        for m in self.mobs.values():
            if not m.alive and not m.npc.once:
                m.respawn_in -= 1
                if m.respawn_in <= 0:
                    if m.npc.chance >= 1 or self.rng.random() < m.npc.chance:
                        self._respawn(m)
                    else:
                        m.respawn_in = m.npc.respawn
            elif m.iid not in self.fighting:
                m.hp, m.neili, m.stun = m.max_hp, m.max_neili, 0
                combat.clear_effects(m)
        self._visit()
        self._quest_news()
        return self._flush()

    # ---------- helpers ----------

    def _visit(self) -> None:
        if self.player.room not in self.player.visited:
            self.player.visited.append(self.player.room)

    def say(self, text: str, kind: str = "info") -> None:
        self.out.append(Msg(text, kind))

    def _flush(self) -> list[Msg]:
        out, self.out = self.out, []
        return out

    @property
    def room(self):
        return self.world.rooms[self.player.room]

    def mobs_here(self) -> list[Mob]:
        return [m for m in self.mobs.values() if m.room == self.player.room and self.present(m)]

    def open(self, direction: str, room: str = "") -> bool:
        lock = self.world.rooms[room or self.player.room].locks.get(direction)
        return lock is None or self.check(lock.need) or bool(lock.open_after and self.check(lock.open_after))

    def exits(self, room: str = "") -> dict[str, str]:
        """Exits the player can see here (or in `room`): hidden ones only once they are open."""
        r = self.world.rooms[room or self.player.room]
        return {d: dest for d, dest in r.exits.items()
                if not (d in r.locks and r.locks[d].hidden) or self.open(d, r.id)}

    def reachable(self, start: str, within: set[str] | None = None) -> dict[str, tuple[str, str] | None]:
        """Rooms one can walk to from `start` through open exits (only through `within`, if
        given), each with the (room, direction) it is entered from."""
        came: dict[str, tuple[str, str] | None] = {start: None}
        queue = [start]
        for r in queue:
            for d, nxt in self.exits(r).items():
                if nxt not in came and self.open(d, r) and (within is None or nxt in within):
                    came[nxt] = (r, d)
                    queue.append(nxt)
        return came

    def path(self, dest: str) -> list[str] | None:
        """Directions from here to `dest` through rooms already visited; None if there is no way."""
        came = self.reachable(self.player.room, set(self.player.visited))
        if dest not in came:
            return None
        steps = []
        while came[dest]:
            dest, d = came[dest]
            steps.append(d)
        return steps[::-1]

    def run_events(self, trigger: str) -> None:
        """Chance encounters (奇遇) in the current room for this trigger."""
        p = self.player
        for e in self.world.events.values():
            if (e.room != p.room or e.on != trigger or f"event:{e.id}" in p.flags
                    or not self.check(e.need) or self.rng.random() >= e.chance):
                continue
            self.set_flag(f"event:{e.id}")
            self.say((f"【{e.title}】" if e.title else "") + e.text, "gain" if e.title else "room")
            for iid in e.gives:
                self.add_item(iid)
                self.say(f"你得到了{self.world.items[iid].name}。", "gain")
            if e.pot:
                p.pot += e.pot
                self.say(f"你的潜能增加了 {e.pot} 点。", "gain")
            for flag in e.sets:
                self.set_flag(flag)
            self.change_vars(e.changes)

    def present(self, m: Mob) -> bool:
        n = m.npc
        return (m.alive and self.check(n.need) and not (n.away and self.check(n.away))
                and not (n.once and f"kill:{n.id}" in self.player.flags))

    def props_here(self) -> list[Prop]:
        return [pr for pr in self.room.objects if self.check(pr.need) and not (pr.away and self.check(pr.away))]

    def prop_action(self, pr: Prop, verb: str) -> Topic | None:
        return next((v for v in pr.actions.get(verb, []) if self.check(v.need)), None)

    def prop_verbs(self, pr: Prop) -> list[str]:
        return [v for v in pr.actions if self.prop_action(pr, v)]

    def find_prop(self, token: str) -> Prop | None:
        here = self.props_here()
        for pr in here:
            if token in (pr.id, pr.name):
                return pr
        return next((pr for pr in here if token and token in pr.name), None)

    # ---------- story: conditions, flags, vars, quests ----------

    def met(self, cond: str) -> bool:
        if cond.startswith("!"):
            return not self.met(cond[1:])
        p = self.player
        lhs, op, rhs = split_cmp(cond)
        if op:
            bound = int(rhs)
            kind, _, arg = lhs.partition(":")
            if lhs == "money":
                val = p.money
            elif lhs == "exp":
                val = p.exp
            elif lhs == "pot":
                val = p.pot
            elif kind == "attr":
                val = skills.attr(self.world, p, arg)
            elif kind == "skill":
                val = p.skills.get(arg, 0)
            elif kind == "has":
                val = p.inventory.get(arg, 0)
            elif kind == "var":
                val = p.vars.get(arg, 0)
            else:
                return False
            return _CMP[op](val, bound)
        kind, _, arg = cond.partition(":")
        if kind == "item":
            return arg in p.obtained or arg in p.inventory
        if kind == "has":
            return p.inventory.get(arg, 0) > 0
        if kind == "sect":
            return p.sect == arg
        if kind == "skill":
            return p.skills.get(arg, 0) > 0
        return cond in p.flags

    def check(self, conds: list[str]) -> bool:
        return all(self.met(c) for c in conds)

    def set_flag(self, flag: str) -> None:
        if flag not in self.player.flags:
            self.player.flags.append(flag)

    def change_vars(self, changes: dict[str, int]) -> None:
        for k, delta in changes.items():
            if not delta:
                continue
            self.player.vars[k] = self.player.vars.get(k, 0) + delta
            if (label := self.world.vars.get(k)):
                verb = "增加" if delta > 0 else "减少"
                self.say(f"你的{label}{verb}了 {abs(delta)} 点。（{self.player.vars[k]}）",
                         "gain" if delta > 0 else "warn")

    def topic(self, m: Mob, name: str):
        """The answer m gives about `name` right now, or None."""
        return next((v for v in m.npc.ask.get(name, []) if self.check(v.need)), None)

    def reward(self, exp: int = 0, pot: int = 0, money: int = 0) -> None:
        p = self.player
        if not (exp or pot or money):
            return
        p.exp, p.pot, p.money = p.exp + exp, p.pot + pot, p.money + money
        skills.refresh(self.world, p)
        gains = [f"{exp} 点经验" if exp else "", f"{pot} 点潜能" if pot else "", f"{money} 两银子" if money else ""]
        self.say("你获得了 " + "、".join(x for x in gains if x) + "。", "gain")

    def _finish_topic(self, t: Topic, giver: str, choice_key: tuple[str, str]) -> None:
        before = {m.iid for m in self.mobs_here()}
        for flag in t.sets:
            self.set_flag(flag)
        self.change_vars(t.changes)
        for iid in t.gives:
            if not self.unique_taken(iid):
                self.add_item(iid)
                name = self.world.items[iid].name
                self.say(f"{giver}把{name}交给了你。" if giver else f"你得到了{name}。", "gain")
        for sid, level in t.grants.items():
            skills.grant(self, self.world.skills[sid], level)
        if t.note:
            self.say(t.note, "gain")
        self.choice = (*choice_key, t.replies) if t.replies else None
        if (opts := self.replies()):
            self.say("你可以回答（输入「答 1」，或点菜单里的按钮）：　"
                     + "　".join(f"{i}.{r.label}" for i, r in enumerate(opts, 1)), "room")
        self.fighting = [iid for iid in self.fighting if self.present(self.mobs[iid])]
        if not self.fighting:
            self.held = False
        if (appeared := [m for m in self.mobs_here() if m.iid not in before]):
            combat.on_enter(self, appeared)

    def answer(self, m: Mob, t: Topic) -> None:
        """m says answer t; whatever it hands over, takes or sets happens, and its replies
        become what the player can say back."""
        if t.cost > 0 and self.player.money >= t.cost:
            self.player.money -= t.cost
            self.say(f"你付给{m.name} {t.cost} 两银子。", "dim")
        for iid in t.takes:
            if self.player.inventory.get(iid):
                self.remove_item(iid)
                self.say(f"你把{self.world.items[iid].name}交给了{m.name}。", "dim")
        self.say(said(m.name, m.npc.verb, t.text), "say")
        self._finish_topic(t, m.name, ("mob", m.iid))
        if t.fight:
            combat.kill(self, [m.iid])

    def interact(self, pr: Prop, t: Topic) -> None:
        """Act on room object pr with outcome t."""
        if t.cost > 0 and self.player.money >= t.cost:
            self.player.money -= t.cost
            self.say(f"你花去了 {t.cost} 两银子。", "dim")
        for iid in t.takes:
            if self.player.inventory.get(iid):
                self.remove_item(iid)
                self.say(f"你用上了{self.world.items[iid].name}。", "dim")
        self.say(t.text, "room")
        self._finish_topic(t, "", ("prop", f"{self.player.room}:{pr.id}"))

    def replies(self) -> list[Topic]:
        """What the player can choose/say back to whoever or whatever is waiting here."""
        if not self.choice:
            return []
        kind, ref, opts = self.choice
        if kind == "mob":
            m = self.mobs.get(ref)
            if m is None or m.room != self.player.room or not self.present(m):
                return []
        else:
            room_id, _, prop_id = ref.partition(":")
            if room_id != self.player.room or not any(pr.id == prop_id for pr in self.props_here()):
                return []
        return [r for r in opts if self.check(r.need)]

    def topics(self, m: Mob) -> list[str]:
        return [t for t in m.npc.ask if self.topic(m, t)]

    def quest_progress(self) -> dict[str, int]:
        """Quest id -> number of steps done, for the quests that have started.

        A step counts as done when it or any later step is done, so a player who got
        ahead some other way does not see an old step as the current one.
        """
        out = {}
        for q in self.world.quests:
            if self.check(q.start):
                done = [i for i, s in enumerate(q.steps) if self.check(s.done)]
                out[q.id] = max(done) + 1 if done else 0
        return out

    def _quest_news(self) -> None:
        now = self.quest_progress()
        for q in self.world.quests:
            if q.id not in now or now[q.id] == self.progress.get(q.id, -1):
                continue
            n = now[q.id]
            if q.id not in self.progress:
                self.say(f"【记事】新的事情：「{q.title}」", "gain")
            if n == len(q.steps):
                self.say(f"【记事】「{q.title}」完成。" + q.end, "gain")
                self.reward(q.exp, q.pot, q.money)
            else:
                self.say(f"【记事】{self.step_text(q.steps[n])}", "gain")
        self.progress = now

    def step_text(self, s: Step) -> str:
        for v in s.variants:
            if self.check(v.need):
                return v.text
        return s.text

    def ground_here(self) -> dict[str, int]:
        return self.ground.setdefault(self.player.room, {})

    def find_mob(self, token: str) -> Mob | None:
        here = self.mobs_here()
        for m in here:
            if token in (m.iid, m.npc.id, m.name) or (m.npc.title and token == m.npc.title):
                return m
        return next((m for m in here if token and (token in m.name or token in m.npc.title)), None)

    def find_item(self, counts: dict[str, int], token: str) -> Item | None:
        items = [self.world.items[i] for i, n in counts.items() if n > 0]
        for it in items:
            if token in (it.id, it.name):
                return it
        return next((it for it in items if token and token in it.name), None)

    def find_skill(self, token: str) -> Skill | None:
        for s in self.world.skills.values():
            if token in (s.id, s.name):
                return s
        return None

    def add_item(self, item_id: str, n: int = 1) -> None:
        p = self.player
        p.inventory[item_id] = p.inventory.get(item_id, 0) + n
        if self.world.items[item_id].unique and item_id not in p.obtained:
            p.obtained.append(item_id)

    def unique_taken(self, item_id: str) -> bool:
        """A unique item already exists: the player has (had) it, or it lies on some ground."""
        return item_id in self.player.obtained or any(item_id in c for c in self.ground.values())

    def remove_item(self, item_id: str, n: int = 1) -> None:
        p = self.player
        p.inventory[item_id] -= n
        if p.inventory[item_id] <= 0:
            del p.inventory[item_id]
            if p.weapon == item_id:
                p.weapon = ""
            if p.armor == item_id:
                p.armor = ""

    def need_target(self, args: list[str], verb: str) -> Mob | None:
        if not args:
            self.say(f"你要{verb}谁？", "warn")
            return None
        m = self.find_mob(" ".join(args))
        if m is None:
            self.say("这里没有这个人。", "warn")
        return m

    def condition(self, a) -> str:
        r = a.hp / max(1, a.max_hp)
        if r > 0.9:
            return "看起来气血充盈，并没有受伤。"
        if r > 0.6:
            return "似乎受了点轻伤，不过并不碍事。"
        if r > 0.3:
            return "受伤不轻，脚步有些踉跄。"
        return "已经奄奄一息，命在旦夕了！"

    def describe_mob(self, m: Mob) -> str:
        n = m.npc
        title = f"{n.title}「{m.name}」" if n.title else m.name
        look = next((t.text for t in n.looks if self.check(t.need)), None)   # e.g. hurt, not in a fight
        lines = [title, n.desc, look or m.name + self.condition(m)]
        if n.can_fight:
            lines.append(combat.compare(self, m))
        return "\n".join(x for x in lines if x)

    def describe_item(self, it: Item) -> str:
        w = self.world
        lines = [it.name, it.desc]
        extra = "、".join(TRAITS[k](v) for k, v in it.traits.items())
        if it.kind == "weapon":
            lines.append(f"兵器 · {w.skill_types.get(it.skill_type, '')} · 伤害 +{it.damage}" + (f" · {extra}" if extra else ""))
        elif it.kind == "armor":
            lines.append(f"护具 · 防御 +{it.defense}" + (f" · {extra}" if extra else ""))
        if it.kind in ("weapon", "armor") and (it.on_hit or it.on_hurt):
            gear_fx = "；".join(x for x in [
                _gear_apply_brief(w, it.on_hit, "命中时"),
                _gear_apply_brief(w, it.on_hurt, "受击时"),
            ] if x)
            lines.append(f"特效 · {gear_fx}")
        elif it.kind == "drug":
            effects = [f"气血 +{it.hp}" if it.hp else "", f"内力 +{it.neili}" if it.neili else "",
                       *(f"可除{w.effects[e].name}" for e in it.cures),
                       *(f"{ATTRS[a]}永久 +{n}" for a, n in it.attrs.items()),
                       *(f"永久{TRAITS[k](v)}" for k, v in it.traits.items()),
                       *(_drug_apply_brief(w, ap) for ap in it.apply)]
            lines.append("药品 · " + "，".join(e for e in effects if e))
        elif it.kind == "book":
            sk = w.skills[it.skill]
            lines.append(f"秘籍 · 可研读「{sk.name}」至 {it.cap} 级")
        if it.money:
            lines.append(f"打开来，里面有 {it.money} 两银子")
        if it.unique:
            lines.append("要紧之物，世间仅此一件，不能丢弃或出售")
        elif it.value:
            lines.append(f"价值 {it.value} 两银子")
        return "\n".join(x for x in lines if x)

    def describe_prop(self, pr: Prop) -> str:
        verbs = self.prop_verbs(pr)
        lines = [pr.name, pr.desc]
        if verbs:
            lines.append("可以：" + "、".join(verbs))
        return "\n".join(x for x in lines if x)

    def _respawn(self, m: Mob) -> None:
        fresh = spawn(self.world, m.npc.id, m.iid, m.room)
        self.mobs[m.iid] = fresh
        if fresh.room == self.player.room and self.present(fresh):
            self.say(combat.fmt(self, fresh.npc.arrive, fresh, self.player) if fresh.npc.arrive
                     else f"{fresh.name}走了过来。", "dim")
            combat.on_enter(self, [fresh])


# ---------- moving and looking ----------

@command("go", "走", help="朝某个方向走，例如「北」「n」「go north」")
def go(g: Game, args: list[str]) -> None:
    d = DIR_ALIASES.get(args[0].lower()) if args else None
    if g.fighting:
        g.say("你正在战斗中，脱不开身！想走就先「逃跑」。", "warn")
        return
    if d is None or d not in g.exits():
        g.say("这个方向没有路。", "warn")
        return
    if not g.open(d):
        g.say(g.room.locks[d].text, "warn")
        return
    _step(g, d, f"你往{DIRECTIONS[d]}走去，来到了「{g.world.rooms[g.room.exits[d]].name}」。")


def _step(g: Game, d: str, text: str = "") -> None:
    """Walk through an open exit, say `text`, then meet whoever and whatever is there."""
    g.last_room, g.player.room = g.player.room, g.room.exits[d]
    g._visit()
    if text:
        g.say(text, "room")
    combat.on_enter(g, g.mobs_here())
    g.run_events("enter")


@command("goto", "去往", "前往", "去", help="走到去过的地方，例如「去往 客栈」；路上遇到动手的就停下")
def goto(g: Game, args: list[str]) -> None:
    w, p = g.world, g.player
    name = " ".join(args)
    if name.lower() in DIR_ALIASES:            # 「去 北」
        go(g, args)
        return
    if g.fighting:
        g.say("你正在战斗中，脱不开身！想走就先「逃跑」。", "warn")
        return
    matches = ([r for r in p.visited if name == r]
               or [r for r in p.visited if name == w.rooms[r].name]
               or [r for r in p.visited if name and name in w.rooms[r].name])
    dest = next((r for r in matches if r != p.room), matches[0] if matches else None)
    if dest is None:
        g.say("你没去过这个地方。" if name else "你要去哪里？", "warn")
        return
    if dest == p.room:
        g.say(f"你就在「{w.rooms[dest].name}」。", "warn")
        return
    steps = g.path(dest)
    if steps is None:
        g.say(f"眼下没有路能走到「{w.rooms[dest].name}」。", "warn")
        return
    passed: list[str] = []
    for d in steps:
        mark = len(g.out)
        _step(g, d)
        passed.append(g.room.name)
        if len(g.out) > mark or p.room == dest:    # something happened here, or arrived
            *way, there = passed
            g.out.insert(mark, Msg((f"你经过{'、'.join(way)}，" if way else "你") + f"来到了「{there}」。", "room"))
            passed = []
        if g.fighting:                             # set upon on the way
            break


@command("look", "l", "看", "观察", "查看", help="观察四周，或「看 某人/某物」", passive=True)
def look(g: Game, args: list[str]) -> None:
    if not args:
        r = g.room
        g.say(f"【{r.name}】{r.area and ' · ' + r.area}", "room")
        g.say(r.desc)
        exits = "、".join(f"{DIRECTIONS[d]}（{g.world.rooms[dest].name}{'，不通' if not g.open(d) else ''}）"
                         for d, dest in g.exits().items())
        g.say(f"出口：{exits or '无'}", "dim")
        if (people := g.mobs_here()):
            g.say("这里有：" + "、".join(m.name for m in people), "dim")
        if (props := g.props_here()):
            g.say("景物：" + "、".join(pr.name for pr in props), "dim")
        if (things := g.ground_here()):
            g.say("地上有：" + "、".join(_with_count(g.world.items[i].name, n) for i, n in things.items()), "dim")
        return
    token = " ".join(args)
    if (m := g.find_mob(token)):
        g.say(g.describe_mob(m))
    elif (it := (g.find_item(g.player.inventory, token)
                 or g.find_item(g.ground_here(), token)
                 or g.find_item({i: 1 for v in _sellers(g) for i in v.npc.sells}, token))):
        g.say(g.describe_item(it))
    elif (pr := g.find_prop(token)):
        g.say(g.describe_prop(pr))
    else:
        g.say("你要看什么？", "warn")


def _with_count(name: str, n: int) -> str:
    return name if n == 1 else f"{name}×{n}"


@command("score", "hp", "状态", help="查看自己的状态", passive=True)
def score(g: Game, args: list[str]) -> None:
    p, w = g.player, g.world
    sect = w.sects.get(p.sect, "无门无派")
    g.say(f"{p.name}  {sect}" + (f"  师父：{w.npcs[p.master].name}" if p.master else ""), "room")
    bonus = skills.attr_bonus(w, p)
    g.say("  ".join(f"{label} {p.attrs[a] + bonus[a]}" + (f"（先天 {p.attrs[a]}，武功 +{bonus[a]}）" if bonus[a] else "")
                    for a, label in ATTRS.items()))
    g.say(f"气血 {p.hp}/{p.max_hp}  内力 {p.neili}/{p.max_neili}  精神 {p.jing}/{p.max_jing}")
    g.say(f"经验 {p.exp}  潜能 {p.pot}  银两 {p.money}")
    if p.traits:
        g.say("天赋  " + "、".join(TRAITS[k](v) for k, v in p.traits.items()))
    if w.vars:
        g.say("  ".join(f"{label} {p.vars.get(k, 0)}" for k, label in w.vars.items()))


@command("help", "帮助", "?", help="显示这份命令列表", passive=True)
def help_(g: Game, args: list[str]) -> None:
    g.say("可用的命令（也可以直接用鼠标点击房间里的出口、人物和物品）：", "room")
    for names, text in HELP:
        g.say(f"  {names} — {text}", "dim")


def _parse_slot(args: list[str]) -> int | None:
    if not args:
        return None
    if args[0].isdigit() and 1 <= int(args[0]) <= SAVE_SLOTS:
        return int(args[0])
    return 0


@command("save", "存档", help=f"保存进度，或指定存档位（如「存档 1」～「存档 {SAVE_SLOTS}」）", passive=True)
def save(g: Game, args: list[str]) -> None:
    if g.save_path is None:
        g.say("没有设置存档位置。", "warn")
        return
    slot = _parse_slot(args)
    if slot == 0:
        g.say(f"存档位请填 1 到 {SAVE_SLOTS}。", "warn")
        return
    if slot is None:
        save_player(g.player, g.save_path)
        g.say("进度已保存。", "gain")
        return
    save_player(g.player, slot_path(g.save_path, slot))
    g.say(f"进度已存入存档位 {slot}（{g.room.name}）。", "gain")


@command("load", "读档", help=f"读取手动存档位（如「读档 1」～「读档 {SAVE_SLOTS}」）")
def load_cmd(g: Game, args: list[str]) -> None:
    if g.save_path is None:
        g.say("没有设置存档位置。", "warn")
        return
    slot = _parse_slot(args)
    if not slot:
        g.say(f"要读取哪个存档位？例如：读档 1（1～{SAVE_SLOTS}）", "warn")
        return
    path = slot_path(g.save_path, slot)
    if not path.exists():
        g.say(f"存档位 {slot} 还是空的。", "warn")
        return
    player = load_player(path)
    skills.refresh(g.world, player)
    g.reload(player)
    save_player(g.player, g.save_path)
    g.say(f"已读取存档位 {slot}，回到「{g.room.name}」。", "gain")
    look(g, [])


# ---------- items ----------

@command("inventory", "i", "背包", help="查看随身物品", passive=True)
def inventory(g: Game, args: list[str]) -> None:
    p = g.player
    g.say(f"你身上带着 {p.money} 两银子，以及：", "room")
    if not p.inventory:
        g.say("  什么都没有。", "dim")
    for iid, n in p.inventory.items():
        mark = "（已装备）" if iid in (p.weapon, p.armor) else ""
        g.say(f"  {_with_count(g.world.items[iid].name, n)}{mark}")


@command("get", "take", "拿", "捡", "拾取", help="捡起地上的东西，「捡 all」全部捡起")
def get(g: Game, args: list[str]) -> None:
    here = g.ground_here()
    targets = [g.world.items[i] for i in here] if args == ["all"] else \
        [it] if args and (it := g.find_item(here, " ".join(args))) else []
    if not targets:
        g.say("地上没有这样东西。", "warn")
        return
    for it in targets:
        n = here.pop(it.id)
        g.add_item(it.id, n)
        g.say(f"你捡起了{_with_count(it.name, n)}。")


@command("drop", "丢", "丢弃", help="丢下身上的东西")
def drop(g: Game, args: list[str]) -> None:
    it = g.find_item(g.player.inventory, " ".join(args)) if args else None
    if it is None:
        g.say("你身上没有这样东西。", "warn")
        return
    if it.unique:
        g.say(f"{it.name}是要紧的东西，可不能随手丢掉。", "warn")
        return
    g.remove_item(it.id)
    here = g.ground_here()
    here[it.id] = here.get(it.id, 0) + 1
    g.say(f"你丢下了{it.name}。")


@command("wield", "equip", "wear", "装备", "穿", help="装备兵器或护具")
def wield(g: Game, args: list[str]) -> None:
    p = g.player
    gear = {i: n for i, n in p.inventory.items() if g.world.items[i].kind in ("weapon", "armor")}
    it = g.find_item(gear, " ".join(args)) if args else None
    if it is None:
        g.say("你身上没有可以装备的这样东西。", "warn")
        return
    if it.kind == "weapon":
        p.weapon = it.id
        g.say(f"你戴上了{it.name}。" if it.skill_type == "unarmed" else f"你把{it.name}握在手中。")
    else:
        p.armor = it.id
        g.say(f"你穿上了{it.name}。")


@command("unwield", "unequip", "卸下", "脱", help="卸下兵器或护具")
def unwield(g: Game, args: list[str]) -> None:
    p = g.player
    worn = {i: n for i, n in p.inventory.items() if i in (p.weapon, p.armor)}
    it = g.find_item(worn, " ".join(args)) if args else None
    if it is None:
        g.say("你并没有装备这样东西。", "warn")
        return
    if p.weapon == it.id:
        p.weapon = ""
    else:
        p.armor = ""
    g.say(f"你卸下了{it.name}。")


@command("eat", "use", "服用", "吃", "喝", "用", help="服用药品或食物")
def eat(g: Game, args: list[str]) -> None:
    p = g.player
    drugs = {i: n for i, n in p.inventory.items() if g.world.items[i].kind == "drug"}
    it = g.find_item(drugs, " ".join(args)) if args else None
    if it is None:
        g.say("你身上没有能吃的这样东西。", "warn")
        return
    if it.apply and not g.fighting and not (it.hp or it.neili or it.cures or it.attrs or it.traits):
        g.say(f"{it.name}须在交手时服用。", "warn")
        return
    g.remove_item(it.id)
    hp, neili = min(it.hp, p.max_hp - p.hp), min(it.neili, max(0, p.max_neili - p.neili))
    p.hp += hp
    p.neili += neili
    cured = [g.world.effects[e].name for e in it.cures if p.effects.pop(e, None)]
    for a, n in it.attrs.items():
        p.attrs[a] += n
    for k, v in it.traits.items():
        p.traits[k] = round(p.traits.get(k, 0.0) + v, 4)
    if it.attrs or it.traits:
        skills.refresh(g.world, p)
        g.say("你只觉一股热流直冲四肢百骸，浑身骨节噼啪作响，脱胎换骨一般。", "gain")
    applied = []
    for ap in it.apply:
        if combat.add_effect(g, p, p, ap):
            applied.append(f"获得「{g.world.effects[ap.effect].name}」")
    gains = [f"气血 +{hp}" if hp else "", f"内力 +{neili}" if neili else "",
             f"{'、'.join(cured)}已除" if cured else "", *(f"{ATTRS[a]} +{n}" for a, n in it.attrs.items()),
             *(f"永久{TRAITS[k](v)}" for k, v in it.traits.items()),
             *applied]
    g.say(f"你服下{it.name}，" + ("，".join(x for x in gains if x) or "可惜没什么效果") + "。", "gain")


@command("open", "打开", "拆开", help="打开钱袋之类的东西，例如「打开 钱袋」")
def open_(g: Game, args: list[str]) -> None:
    p = g.player
    n, args = split_count(args, limit=9999)
    pouches = {i: c for i, c in p.inventory.items() if g.world.items[i].money}
    it = g.find_item(pouches, " ".join(args)) if args else None
    if it is None:
        g.say("你身上没有能打开的这样东西。", "warn")
        return
    n = min(n, p.inventory[it.id])
    g.remove_item(it.id, n)
    p.money += it.money * n
    g.say(f"你解开{it.name}{f' ×{n}' if n > 1 else ''}，倒出 {it.money * n} 两银子。", "gain")


def _gear_apply_brief(w: World, applies, when: str) -> str:
    return "；".join(
        f"{when}{f' {ap.chance:.0%} 几率' if ap.chance < 1 else ''}令{'自身' if ap.on_self else '对手'}「{w.effects[ap.effect].name}」+{ap.stacks} 层"
        for ap in applies
    )


def _drug_apply_brief(w: World, ap) -> str:
    ef = w.effects[ap.effect]
    t = "、".join(TRAITS[k](v) for k, v in ef.traits.items())
    name = f"{ef.name}×{ap.stacks}" if ap.stacks > 1 else ef.name
    return f"{name}（{t}，{ef.rounds}回合）" if t else name


def item_brief(w: World, it: Item) -> str:
    """Short one-line summary of an item's stats for shop menus and listings."""
    extra = "、".join(TRAITS[k](v) for k, v in it.traits.items())
    if it.kind == "weapon":
        return f"{w.skill_types.get(it.skill_type, '')} · 伤害 +{it.damage}" + (f" · {extra}" if extra else "")
    if it.kind == "armor":
        return f"护具 · 防御 +{it.defense}" + (f" · {extra}" if extra else "")
    if it.kind == "drug":
        effects = [f"气血 +{it.hp}" if it.hp else "", f"内力 +{it.neili}" if it.neili else "",
                   *(f"解{w.effects[e].name}" for e in it.cures),
                   *(f"{ATTRS[a]}永久 +{n}" for a, n in it.attrs.items()),
                   *(f"永久{TRAITS[k](v)}" for k, v in it.traits.items()),
                   *(_drug_apply_brief(w, ap) for ap in it.apply)]
        return "、".join(e for e in effects if e)
    if it.kind == "book":
        sk = w.skills[it.skill]
        return f"秘籍（{w.grades[sk.grade].name}）· 「{sk.name}」至 {it.cap} 级"
    if it.money:
        return f"内含 {it.money} 两银子"
    return ""


# ---------- trading ----------

def _sellers(g: Game) -> list[Mob]:
    return [m for m in g.mobs_here() if m.npc.sells]


def stock_left(p: Player, npc, iid: str) -> int | None:
    if iid not in npc.stock:
        return None
    return max(0, npc.stock[iid] - p.bought.get(f"{npc.id}:{iid}", 0))


def _match_vendor(sellers: list[Mob], token: str) -> Mob | None:
    for m in sellers:
        if token in (m.iid, m.npc.id, m.name) or (m.npc.title and token == m.npc.title):
            return m
    return next((m for m in sellers if token and (token in m.name or token in m.npc.title)), None)


@command("list", "货物", "买什么", help="看看店里卖什么", passive=True)
def list_(g: Game, args: list[str]) -> None:
    sellers = _sellers(g)
    if not sellers:
        g.say("这里没有人做买卖。", "warn")
        return
    if args:
        v = _match_vendor(sellers, " ".join(args))
        if v is None:
            g.say("这里没有这个人做买卖。", "warn")
            return
        sellers = [v]
    for v in sellers:
        g.say(f"{v.name}的货物：", "room")
        for iid in v.npc.sells:
            it = g.world.items[iid]
            brief = item_brief(g.world, it)
            left = stock_left(g.player, v.npc, iid)
            tag = "" if left is None else ("  [已售罄]" if left == 0 else f"  [余 {left}]")
            g.say(f"  {it.name}  {it.value} 两{tag}" + (f"  （{brief}）" if brief else ""))


@command("buy", "买", help="买东西，例如「买 金创药 3」")
def buy(g: Game, args: list[str]) -> None:
    sellers = _sellers(g)
    if not sellers:
        g.say("这里没有人做买卖。", "warn")
        return
    n, args = split_count(args)
    v = None
    if len(args) >= 2 and (picked := _match_vendor(sellers, args[0])):
        v, args = picked, args[1:]
    query = " ".join(args)
    if v is not None:
        it = g.find_item({i: 1 for i in v.npc.sells}, query) if query else None
    else:
        v, it = sellers[0], None
        if query:
            for cand in sellers:
                if (found := g.find_item({i: 1 for i in cand.npc.sells}, query)):
                    v, it = cand, found
                    break
    if it is None:
        g.say(f"{v.name}说道：「小店没有这样东西。」", "say")
        return
    if it.kind == "book" and (n > 1 or it.id in g.player.inventory):
        g.say(f"{v.name}说道：「{it.name}本店只此一册。」", "say")
        return
    left = stock_left(g.player, v.npc, it.id)
    if left is not None:
        if left <= 0:
            g.say(f"{v.name}说道：「{it.name}已经卖光了。」", "say")
            return
        if n > left:
            g.say(f"{v.name}说道：「{it.name}眼下只剩 {left} 件了。」", "say")
            return
    cost = it.value * n
    if g.player.money < cost:
        g.say(f"{v.name}说道：「客官，您的银子不够啊。」", "say")
        return
    g.player.money -= cost
    if left is not None:
        key = f"{v.npc.id}:{it.id}"
        g.player.bought[key] = g.player.bought.get(key, 0) + n
    g.add_item(it.id, n)
    g.say(f"你花 {cost} 两银子买下了{_with_count(it.name, n)}。")


@command("sell", "卖", help="把东西卖给店家")
def sell(g: Game, args: list[str]) -> None:
    sellers = _sellers(g)
    if not sellers:
        g.say("这里没有人做买卖。", "warn")
        return
    n, args = split_count(args)
    v = sellers[0]
    if len(args) >= 2 and (picked := _match_vendor(sellers, args[0])):
        v, args = picked, args[1:]
    it = g.find_item(g.player.inventory, " ".join(args)) if args else None
    if it is None:
        g.say("你身上没有这样东西。", "warn")
        return
    if it.unique or not it.value:
        g.say(f"{v.name}摆摆手：「这东西小店可不敢收。」", "say")
        return
    n = min(n, g.player.inventory[it.id])
    price = max(1, it.value // 2) * n
    g.remove_item(it.id, n)
    g.player.money += price
    g.say(f"你把{_with_count(it.name, n)}卖了 {price} 两银子。")


# ---------- talking ----------

@command("talk", "交谈", "聊", help="和某人聊聊")
def talk(g: Game, args: list[str]) -> None:
    if not (m := g.need_target(args, "和谁聊")):
        return
    if not (lines := [t for t in m.npc.talk if g.check(t.need)]):
        g.say(f"{m.name}没有理你。", "dim")
        return
    line = g.rng.choice(lines)
    g.say(said(m.name, m.npc.verb, line.text), "say")
    for flag in line.sets:
        g.set_flag(flag)
    g.change_vars(line.changes)


@command("inspect", "examine", "调查", "查", "互动", help="查看或操作房间里的景物，例如「调查 铁匣」或「调查 铁匣 打开」")
def inspect(g: Game, args: list[str]) -> None:
    if not args:
        props = g.props_here()
        if not props:
            g.say("这里没什么可调查的。", "warn")
        else:
            g.say("这里可以调查：" + "、".join(pr.name for pr in props), "dim")
        return
    pr = g.find_prop(args[0])
    if pr is None:
        g.say("这里没有这样东西。", "warn")
        return
    verbs = g.prop_verbs(pr)
    if len(args) == 1:
        if len(verbs) == 1:
            g.choice = None
            g.interact(pr, g.prop_action(pr, verbs[0]))
        else:
            g.say(g.describe_prop(pr))
        return
    token = " ".join(args[1:])
    verb = next((v for v in verbs if token == v), None) or next((v for v in verbs if token and token in v), None)
    if verb is None:
        g.say(f"你没法对{pr.name}做这件事。", "warn")
        return
    g.choice = None
    g.interact(pr, g.prop_action(pr, verb))


@command("ask", "问", "询问", help="向某人打听，例如「问 掌柜 江湖」")
def ask(g: Game, args: list[str]) -> None:
    if len(args) >= 3 and args[1] == "about":
        args = [args[0], *args[2:]]
    if len(args) < 2:
        g.say("你要问谁什么事？例如：问 掌柜 江湖", "warn")
        return
    m = g.find_mob(args[0])
    if m is None:
        g.say("这里没有这个人。", "warn")
        return
    topic = " ".join(args[1:])
    answer = g.topic(m, topic)
    g.choice = None
    g.say(f"你向{m.name}打听「{topic}」的消息。", "dim")
    if answer is None:
        g.say(f"{m.name}摇摇头：「这个我可不清楚。」", "say")
        return
    g.set_flag(f"ask:{m.npc.id}:{topic}")
    g.answer(m, answer)


@command("reply", "答", "回答", help="回答别人的问话，例如「答 1」")
def reply(g: Game, args: list[str]) -> None:
    opts = g.replies()
    if not opts:
        g.say("没有人在等你回答。", "warn")
        return
    token = " ".join(args)
    if token.isdigit() and 1 <= int(token) <= len(opts):
        pick = opts[int(token) - 1]
    else:
        pick = next((r for r in opts if token and token in r.label), None)
    if pick is None:
        g.say("你要怎么回答？" + "　".join(f"{i}.{r.label}" for i, r in enumerate(opts, 1)), "warn")
        return
    kind, ref, _ = g.choice
    if kind == "mob":
        m = g.mobs[ref]
        g.say(f"你说道：{speech(pick.label)}", "dim")
        g.answer(m, pick)
    else:
        _, _, prop_id = ref.partition(":")
        pr = next(pr for pr in g.props_here() if pr.id == prop_id)
        g.say(f"你选择了「{pick.label}」。", "dim")
        g.interact(pr, pick)


@command("quests", "quest", "记事", "任务", help="查看江湖记事（当前要做的事）", passive=True)
def quests(g: Game, args: list[str]) -> None:
    lines = quest_log(g)
    g.say("江湖记事：", "room")
    for text in lines or ["  暂时没有什么要紧的事。"]:
        g.say(text)


def quest_log(g: Game) -> list[str]:
    """Started quests, newest first: finished steps, then the current one."""
    lines = []
    for q in reversed(g.world.quests):
        if q.id not in g.progress:
            continue
        n = g.progress[q.id]
        if n == len(q.steps):
            lines.append(f"【{q.title}】已完成" + (f"　{q.end}" if q.end else ""))
            continue
        lines.append(f"【{q.title}】")
        # no space after the mark: Rich wraps CJK only at spaces and would strand the mark
        lines += [f"✓{g.step_text(s)}" for s in q.steps[:n]]
        lines.append(f"→{g.step_text(q.steps[n])}")
    return lines


# Imported last so the general commands come first in the help list.
from . import combat, skills  # noqa: E402
