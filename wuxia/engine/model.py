"""World templates (loaded from TOML) and runtime state (player, NPC instances)."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

# Direction id -> label shown to the player.
DIRECTIONS = {
    "north": "北", "south": "南", "east": "东", "west": "西",
    "northeast": "东北", "northwest": "西北", "southeast": "东南", "southwest": "西南",
    "up": "上", "down": "下", "enter": "里", "out": "外",
}

ATTRS = {"str": "膂力", "con": "根骨", "dex": "身法", "int": "悟性"}
CMP_OPS = (">=", "<=", "==", "!=", ">", "<")

# Conditions (used by quests, ask topics, room objects, locked exits and NPCs) are strings:
# "item:<id>" (has or once had it), "has:<id>" (has it now, or "has:<id>>=2"), "sect:<id>",
# "skill:<id>" (knows it, or "skill:<id>>=50"), "attr:<str|con|dex|int>>=20",
# "var:<name>>=3", "money>=100", "exp>=500", "pot>=50", "kill:<npc>",
# "ask:<npc>:<topic>", "event:<id>", or any flag set by a topic / object / event.
# A leading "!" negates. A list of conditions means all of them.


def split_cmp(expr: str) -> tuple[str, str, str]:
    """Split 'attr:int>=20' -> ('attr:int', '>=', '20'), or (expr, '', '') if plain."""
    for op in CMP_OPS:
        if op in expr:
            lhs, _, rhs = expr.partition(op)
            return lhs.strip(), op, rhs.strip()
    return expr, "", ""


# ---------- templates ----------

@dataclass
class Move:
    name: str
    text: str          # template: $N attacker, $n defender, $w weapon, $l body part
    power: int
    type: str = ""     # for an art of several attack types: the one this move is used with


@dataclass
class Effect:
    """A stackable state (层数状态) that hits and performs lay on someone. Each stack adds
    `traits` (see loader.TRAITS) and costs `dot` qi-xue per round; the state fades `rounds`
    rounds after a stack was last added and ends with the fight."""
    id: str
    name: str
    max: int = 5
    rounds: int = 3
    dot: int = 0
    traits: dict[str, float] = field(default_factory=dict)
    buff: bool = False
    tick_text: str = ""  # shown each round it hurts; $N is the sufferer


@dataclass
class Apply:
    """Lay `stacks` of an effect on the opponent (or on oneself), with some chance."""
    effect: str
    stacks: int = 1
    chance: float = 1.0
    on_self: bool = False


@dataclass
class Perform:
    name: str
    text: str
    cost: int          # neili
    cooldown: int      # rounds
    hits: int = 1
    mult: float = 1.0
    stun: int = 0
    heal: int = 0      # self perform: flat qi-xue healing ...
    heal_pct: int = 0  # ... and/or a share of max hp
    neili_pct: int = 0  # self perform: restore a share of max neili
    cleanse: bool = False  # self perform: shake off being stunned and every harmful state
    apply: list[Apply] = field(default_factory=list)  # states laid on after the perform
    scale_effect: str = ""       # own effect id whose stacks boost `mult`
    scale_mult: float = 0.0      # extra mult added per stack of `scale_effect`
    consume_effect: bool = False  # consume `scale_effect` stacks when firing

    @property
    def self_only(self) -> bool:
        return bool(
            self.heal or self.heal_pct or self.neili_pct or self.cleanse
            or (self.apply and all(a.on_self for a in self.apply)
                and self.hits == 1 and self.mult == 1.0 and not self.stun and not self.scale_effect)
        )


@dataclass
class Stage:
    """A named insight unlocked when the skill reaches `level` (like 境界 in wuxia games)."""
    level: int
    name: str
    desc: str
    traits: dict[str, float] = field(default_factory=dict)
    on_hit: list[Apply] = field(default_factory=list)
    on_hurt: list[Apply] = field(default_factory=list)


@dataclass
class Skill:
    id: str
    name: str
    types: list[str]
    basic: bool = False
    desc: str = ""
    moves: list[Move] = field(default_factory=list)
    perform: Perform | None = None
    dodge_text: str = ""
    parry_text: str = ""
    grade: int = 0                                        # index into World.grades
    traits: dict[str, float] = field(default_factory=dict)  # passive effects, see loader.TRAITS
    stages: list[Stage] = field(default_factory=list)
    on_hit: list[Apply] = field(default_factory=list)     # states laid on by a landed hit
    on_hurt: list[Apply] = field(default_factory=list)    # states laid on when taking a landed hit
    growth: dict[str, int] = field(default_factory=dict)    # inner arts: hp / neili per level


@dataclass
class Grade:
    name: str
    cost: float = 1.0  # multiplies the progress needed per level
    color: str = ""    # how the grade's name is shown


@dataclass
class Topic:
    """One answer to an ask topic; a topic may have several, the first available is used.
    An answer may end with `replies`: what the player can say back, each answered in turn."""
    text: str
    need: list[str] = field(default_factory=list)
    sets: list[str] = field(default_factory=list)       # flags set when asked
    changes: dict[str, int] = field(default_factory=dict)  # counters (reputation/favor/karma): var -> delta
    note: str = ""                                       # shown as a highlighted line
    gives: list[str] = field(default_factory=list)      # unique items handed over (quest rewards)
    takes: list[str] = field(default_factory=list)      # items the player hands over (need "has:<id>")
    cost: int = 0                                        # silver the player pays (need "money>=<cost>")
    label: str = ""                                      # a reply: what the player says
    replies: list[Topic] = field(default_factory=list)
    grants: dict[str, int] = field(default_factory=dict)  # arts passed on (传功): skill id -> level
    fight: bool = False                                  # challenge the speaking NPC immediately


@dataclass
class Lock:
    need: list[str]
    text: str = "这个方向的路走不通。"
    hidden: bool = False   # not shown at all until the conditions hold
    open_after: list[str] = field(default_factory=list)  # reopen once a temporary blockade ends


@dataclass
class Event:
    """A chance encounter (奇遇): when the player enters `room` (on = "enter"), meditates
    there (on = "meditate") or has just beaten the last enemy there (on = "won"), it may
    happen, once per playthrough. Afterwards the condition "event:<id>" holds."""
    id: str
    room: str
    text: str
    on: str = "enter"
    chance: float = 1.0
    need: list[str] = field(default_factory=list)
    gives: list[str] = field(default_factory=list)   # items
    pot: int = 0
    sets: list[str] = field(default_factory=list)
    changes: dict[str, int] = field(default_factory=dict)
    title: str = "奇遇"                                # the message's 【tag】; empty for a plain story beat


@dataclass
class Step:
    text: str
    done: list[str]
    variants: list[Topic] = field(default_factory=list)  # conditional texts; first matching wins
@dataclass
class Weak:
    """Something the player found out or did beforehand that tells once the fight with an
    NPC begins: `text` is shown ($N the player, $n the NPC) and `apply` lays states on it."""
    need: list[str]
    text: str
    apply: list[Apply] = field(default_factory=list)


@dataclass
class Quest:
    id: str
    title: str
    steps: list[Step]
    start: list[str] = field(default_factory=list)
    end: str = ""                                        # shown when every step is done
    exp: int = 0                                         # rewards, paid once the quest is done
    pot: int = 0
    money: int = 0
@dataclass
class Item:
    id: str
    name: str
    kind: str          # weapon / armor / drug / book / misc
    desc: str = ""
    value: int = 0     # price in silver; 0 = cannot be sold
    damage: int = 0
    skill_type: str = ""
    defense: int = 0
    hp: int = 0
    neili: int = 0
    skill: str = ""    # book: the skill it teaches
    cap: int = 0       # book: highest level it can teach
    need: list[str] = field(default_factory=list)   # book: conditions required to read it
    need_text: str = ""                             # book: shown when `need` does not hold
    cures: list[str] = field(default_factory=list)  # drug: states (effect ids) it removes
    attrs: dict[str, int] = field(default_factory=dict)  # drug: permanent attribute gains
    traits: dict[str, float] = field(default_factory=dict)  # weapon/armor: passive traits while equipped
    apply: list[Apply] = field(default_factory=list)        # drug: states applied to self when eaten
    on_hit: list[Apply] = field(default_factory=list)       # weapon: states laid on when a hit lands
    on_hurt: list[Apply] = field(default_factory=list)      # weapon/armor: states laid on when taking a hit
    money: int = 0     # silver inside, taken out with 打开 (a purse)
    unique: bool = False  # one per playthrough: drops only once, cannot be dropped or sold


@dataclass
class NPC:
    id: str
    name: str
    title: str = ""
    desc: str = ""
    attrs: dict[str, int] = field(default_factory=lambda: {"str": 15, "con": 15, "dex": 15, "int": 15})
    hp: int = 100
    neili: int = 0
    skills: dict[str, int] = field(default_factory=dict)
    enabled: dict[str, str] = field(default_factory=dict)
    weapon: str = ""
    armor: str = ""
    moves: list[Move] = field(default_factory=list)   # natural attacks (beasts)
    on_hit: list[Apply] = field(default_factory=list)  # ... and the states they lay on
    talk: list[Topic] = field(default_factory=list)  # chat lines; those whose `need` holds are picked at random
    looks: list[Topic] = field(default_factory=list)  # how it looks now, in place of the health line (first that holds)
    verb: str = "说道"                                # how its words are introduced
    ask: dict[str, list[Topic]] = field(default_factory=dict)
    teaches: list[str] = field(default_factory=list)
    teach_need: list[str] = field(default_factory=list)               # teaches only once these hold (refuse_text otherwise)
    teach_needs: dict[str, list[str]] = field(default_factory=dict)   # per-skill conditions on top of teach_need
    teach_refuse: dict[str, str] = field(default_factory=dict)        # per-skill refusal lines
    price: int = 0                                    # silver per lesson
    sells: list[str] = field(default_factory=list)
    stock: dict[str, int] = field(default_factory=dict)  # optional per-item purchase limit at this vendor
    sect: str = ""                                    # teaches only members of this sect
    master: bool = False                              # accepts apprentices
    requires_item: str = ""
    gift: str = ""
    accept_text: str = ""
    refuse_text: str = ""
    can_fight: bool = False
    aggressive: bool = False
    greet: str = ""
    exp: int = 0
    pot: int = 0
    money: int = 0
    loot: list[tuple[str, float]] = field(default_factory=list)
    loot_need: dict[str, list[str]] = field(default_factory=dict)  # optional conditions per loot item
    respawn: int = 30                                 # ticks
    need: list[str] = field(default_factory=list)     # only present while these hold
    away: list[str] = field(default_factory=list)     # absent while all of these hold (e.g. off on a chapter's errand)
    once: bool = False                                # never comes back after being killed
    chance: float = 1.0                               # odds of turning up each time it could (at start, on respawn)
    arrive: str = ""                                  # said when it turns up where the player is
    last_words: str = ""                              # said when killed
    defeat: str = ""                                  # replaces the death line, e.g. a sparring partner yielding
    flee_at: float = 0.0                              # beaten once its qi-xue drops to this share: it withdraws
    weak: list[Weak] = field(default_factory=list)    # weak spots the player may have learned of


@dataclass
class Prop:
    """An interactive object in a room (碑文、暗格、铁匣、机关): looked at, or acted on."""
    id: str
    name: str
    desc: str = ""
    need: list[str] = field(default_factory=list)
    away: list[str] = field(default_factory=list)
    actions: dict[str, list[Topic]] = field(default_factory=dict)  # verb -> variants (first matching)


@dataclass
class Room:
    id: str
    name: str
    area: str = ""
    desc: str = ""
    exits: dict[str, str] = field(default_factory=dict)
    npcs: list[str] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    locks: dict[str, Lock] = field(default_factory=dict)   # direction -> what it takes to pass
    objects: list[Prop] = field(default_factory=list)      # interactive scenery in this room


@dataclass
class World:
    name: str
    intro: str
    start: str
    respawn: str
    skill_types: dict[str, str]          # type id -> name
    sects: dict[str, str]                # sect id -> name
    rooms: dict[str, Room]
    items: dict[str, Item]
    npcs: dict[str, NPC]
    skills: dict[str, Skill]
    start_money: int = 0
    start_pot: int = 0
    start_items: list[str] = field(default_factory=list)
    grades: list[Grade] = field(default_factory=lambda: [Grade("入门")])
    quests: list[Quest] = field(default_factory=list)
    effects: dict[str, Effect] = field(default_factory=dict)
    events: dict[str, Event] = field(default_factory=dict)
    area_respawn: dict[str, str] = field(default_factory=dict)   # area -> where you wake up after a defeat there
    vars: dict[str, str] = field(default_factory=dict)           # optional named counters (id -> display name)

    @cached_property
    def basics(self) -> dict[str, str]:
        """Skill type -> id of its basic skill."""
        return {t: s.id for s in self.skills.values() if s.basic for t in s.types}


# ---------- runtime ----------

@dataclass(kw_only=True)
class Actor:
    name: str
    attrs: dict[str, int]
    hp: int
    max_hp: int
    neili: int = 0
    max_neili: int = 0
    skills: dict[str, int] = field(default_factory=dict)    # skill id -> level
    enabled: dict[str, str] = field(default_factory=dict)   # skill type -> skill id
    weapon: str = ""
    armor: str = ""
    cooldowns: dict[str, int] = field(default_factory=dict)  # skill id -> rounds left
    stun: int = 0
    effects: dict[str, list[int]] = field(default_factory=dict)  # effect id -> [stacks, rounds left]
    revived: bool = False                                        # used up "revive" this fight


@dataclass(kw_only=True)
class Player(Actor):
    room: str
    jing: int = 0
    max_jing: int = 0
    exp: int = 0
    pot: int = 0
    money: int = 0
    inventory: dict[str, int] = field(default_factory=dict)  # item id -> count
    points: dict[str, int] = field(default_factory=dict)     # skill id -> progress
    sect: str = ""
    master: str = ""
    meditating: bool = False
    obtained: list[str] = field(default_factory=list)       # unique items ever picked up
    flags: list[str] = field(default_factory=list)          # story progress, see conditions above
    vars: dict[str, int] = field(default_factory=dict)      # numeric counters (karma, favor, reputation, ...)
    traits: dict[str, float] = field(default_factory=dict)  # permanent innate traits from elixirs
    bought: dict[str, int] = field(default_factory=dict)    # "npc_id:item_id" -> count bought from limited stock
    visited: list[str] = field(default_factory=list)        # rooms been to: where 去往 can take you
    played: int = 0                                         # seconds of play: world ticks so far


@dataclass(kw_only=True)
class Mob(Actor):
    iid: str           # instance id, e.g. "wolf#1"
    npc: NPC
    room: str
    alive: bool = True
    respawn_in: int = 0
