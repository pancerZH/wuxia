"""Martial arts: effective levels, learning, practice, enabling, apprenticeship, meditation.

All tuning numbers are at the top of this file.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .commands import command, split_count
from .text import said, speech
from .model import ATTRS, Actor, Mob, Player, Skill, World

if TYPE_CHECKING:
    from .game import Game

UNARMED = "unarmed"
LEARN_JING = 5          # 精神 per lesson / per reading
LEARN_POT = 1           # 潜能 per lesson / per reading
PRACTICE_JING = 5
IDLE_FORCE_SHARE = 0.5  # an inner art that is not enabled still gives this share of its growth
JING_PER_LEVEL = 2      # max 精神 grows with the level cap experience allows
JING_REGEN = 1          # out of combat, 1/JING_REGEN of max 精神 comes back every tick
PRACTICE_NEILI = 5
FIGHT_SHARE = 1.0      # each round of a fight: one practice for every art in use and its basic skill
PERFORM_SHARE = 5      # a perform used by hand in a fight: five practices for its art and basic skill
MAX_REPEAT = 50
ATTR_LEVELS = 10       # 膂力 / 根骨 / 身法 grow by one for every ten levels of the basic skill behind them
REALMS_PER_INT = 3     # 悟性 grows by one for every three 境界 reached


def need_points(level: int, cost: float = 1.0) -> int:
    """Progress needed to go from `level` to `level + 1`; higher grades cost more."""
    return int((5 + level * level // 4) * cost)


def need_for(world: World, skill: Skill, level: int) -> int:
    return need_points(level, world.grades[skill.grade].cost)


def enabled_skills(world: World, a: Actor) -> list[Skill]:
    return [world.skills[s] for s in dict.fromkeys(a.enabled.values())]


def unlocked(a: Actor, skill: Skill) -> list:
    return [st for st in skill.stages if a.skills.get(skill.id, 0) >= st.level]


def attr_bonus(world: World, p: Player) -> dict[str, int]:
    """What the player's arts add to the attributes they were born with: 膂力 from the best
    basic attack skill, 根骨 from 基本内功, 身法 from 基本轻功, 悟性 from the 境界 reached."""
    def basic(t: str) -> int:
        return p.skills.get(world.basics[t], 0)
    attack = max((basic(t) for t in world.basics if t not in ("force", "dodge", "parry")), default=0)
    realms = sum(len(unlocked(p, world.skills[s])) for s in p.skills)
    return {"str": attack // ATTR_LEVELS, "con": basic("force") // ATTR_LEVELS,
            "dex": basic("dodge") // ATTR_LEVELS, "int": realms // REALMS_PER_INT}


def attr(world: World, a: Actor, name: str) -> int:
    """An attribute as it stands now. NPCs are written with theirs as they are."""
    return a.attrs[name] + (attr_bonus(world, a)[name] if isinstance(a, Player) else 0)


def trait(world: World, a: Actor, name: str) -> float:
    """Sum of a passive trait over the enabled skills, the stages reached in them,
    equipped gear, innate player traits, and the states (effects) on the actor, stack by stack."""
    gear = sum(world.items[iid].traits.get(name, 0) for iid in (a.weapon, a.armor) if iid)
    innate = a.traits.get(name, 0) if isinstance(a, Player) else 0
    return (sum(s.traits.get(name, 0) + sum(st.traits.get(name, 0) for st in unlocked(a, s))
                for s in enabled_skills(world, a))
            + gear + innate
            + sum(world.effects[e].traits.get(name, 0) * n for e, (n, _) in a.effects.items()))


def force_growth(world: World, a: Actor) -> tuple[int, int]:
    """(qi-xue, neili cap) that come from internal arts: half the basic level counts with
    the default growth, the enabled inner art with its own growth per level, and every
    other inner art known with a share of it (its foundation is not lost)."""
    half_basic = a.skills.get(world.basics["force"], 0) // 2
    hp, neili = half_basic * 6, half_basic * 10
    for sid, lv in a.skills.items():
        s = world.skills[sid]
        if s.basic or "force" not in s.types:
            continue
        share = 1 if a.enabled.get("force") == sid else IDLE_FORCE_SHARE
        hp += int(lv * s.growth.get("hp", 6) * share)
        neili += int(lv * s.growth.get("neili", 10) * share)
    return hp, neili


def neili_regen(world: World, a: Actor) -> int:
    return int(trait(world, a, "neili_regen"))


def exp_cap(exp: int) -> int:
    """Highest skill level the player's experience can support (integer cube root of exp*10)."""
    v = exp * 10
    n = round(v ** (1 / 3))
    while n ** 3 > v:
        n -= 1
    while (n + 1) ** 3 <= v:
        n += 1
    return max(10, n)


def learn_gain(world: World, p: Player, rng) -> int:
    return 6 + attr(world, p, "int") // 2 + rng.randint(0, 4)


def eff(world: World, a: Actor, type_: str) -> int:
    """Effective level for a skill type: enabled special skill + half the basic skill."""
    basic = a.skills.get(world.basics.get(type_, ""), 0)
    special = a.enabled.get(type_)
    return a.skills.get(special, 0) + basic // 2 if special else basic // 2


def meditate_rate(world: World, a: Actor) -> int:
    """Neili one tick of meditation brings back: the higher the enabled inner art's grade,
    the faster (入门 x1, 三流 x2, 二流 x3 ...)."""
    grade = active_skill(world, a, "force").grade
    return 3 + eff(world, a, "force") * (1 + grade) // 3


def neili_cap(world: World, a: Actor) -> int:
    return int(force_growth(world, a)[1] * (1 + trait(world, a, "neili_bonus") / 100))


def attack_type(world: World, a: Actor) -> str:
    return world.items[a.weapon].skill_type if a.weapon else UNARMED


def active_skill(world: World, a: Actor, type_: str) -> Skill:
    return world.skills[a.enabled.get(type_) or world.basics[type_]]


def refresh(world: World, p: Player) -> None:
    """Recompute the derived maxima after attributes or skills change."""
    base = 60 + attr(world, p, "con") * 6 + force_growth(world, p)[0]
    p.max_hp = int(base * (1 + trait(world, p, "hp_bonus") / 100))
    p.max_jing = 40 + attr(world, p, "int") * 3 + exp_cap(p.exp) * JING_PER_LEVEL
    p.hp, p.jing = min(p.hp, p.max_hp), min(p.jing, p.max_jing)


def improve(g: Game, skill: Skill, points: int, cap: int | None = None) -> bool:
    """Add progress to a skill; return True if it gained a level. At `cap` the progress
    stops just short of the next level, and the level comes once the cap rises."""
    p, w = g.player, g.world
    before = lv = p.skills.get(skill.id, 0)
    total = p.points.get(skill.id, 0) + points
    attrs = attr_bonus(w, p)
    while total >= need_for(w, skill, lv) and (cap is None or lv < cap):
        total -= need_for(w, skill, lv)
        lv += 1
    if cap is not None and lv >= cap:
        total = min(total, need_for(w, skill, lv) - 1)
    p.skills[skill.id], p.points[skill.id] = lv, total
    if lv == before:
        return False
    _grown(g, skill, before, attrs)
    return True


def grant(g: Game, skill: Skill, level: int) -> None:
    """An art passed on (传功): the player knows it at `level` at once, if not already higher."""
    p = g.player
    before, attrs = p.skills.get(skill.id, 0), attr_bonus(g.world, p)
    if before >= level:
        return
    p.skills[skill.id], p.points[skill.id] = level, 0
    g.say(f"你学会了「{skill.name}」，一下子就到了 {level} 级！", "gain")
    _grown(g, skill, before, attrs)


def _grown(g: Game, skill: Skill, before: int, attrs: dict[str, int]) -> None:
    """After a skill went up from `before`: new maxima, and the realms and attributes gained."""
    p, w = g.player, g.world
    refresh(w, p)
    for st in skill.stages:
        if before < st.level <= p.skills[skill.id]:
            g.say(f"【境界】你的「{skill.name}」到了 {st.level} 级，领悟了「{st.name}」。{st.desc}", "gain")
    now = attr_bonus(w, p)
    for a, label in ATTRS.items():
        if now[a] > attrs[a]:
            g.say(f"你的{label}提升了！（{attr(w, p, a)}）", "gain")


def fight_gain(g: Game, types: list[str], share: float) -> None:
    """What fighting teaches: for each skill type used, the basic skill grows up to what
    experience allows, and the art enabled on it up to the basic skill."""
    p, w = g.player, g.world
    cap, seen = exp_cap(p.exp), set()
    for t in types:
        if t not in w.basics:
            continue
        basic = w.skills[w.basics[t]]
        points = max(1, int((2 + p.skills.get(basic.id, 0) // 4) * share))
        for s in (basic, w.skills.get(p.enabled.get(t) or "")):
            if s is None or s.id in seen:
                continue
            seen.add(s.id)
            limit = cap if s is basic else min(cap, p.skills.get(basic.id, 0))
            if improve(g, s, points, limit):
                g.say(f"你在实战中对「{s.name}」有了新的领悟，升到了 {p.skills[s.id]} 级！", "gain")


AUTO_WORDS = {"auto", "挂机", "自动"}
AUTO_BATCH = 10
AUTO_BATCH_MAX = 80


def auto_batch(world: World, skill: Skill, level: int) -> int:
    """Steps per auto-training tick: stays at AUTO_BATCH early on, then scales up with
    level and grade cost so high-level arts do not stall."""
    if level < 20:
        return AUTO_BATCH
    cost = world.grades[skill.grade].cost
    return min(AUTO_BATCH_MAX, AUTO_BATCH + int((level - 15) * cost))


def auto_speed(g: Game, mode: str, skill: Skill) -> int:
    """Effective steps per tick (time-acceleration multiplier) for auto-training."""
    lv = g.player.skills.get(skill.id, 0)
    jing_cost = PRACTICE_JING if mode == "practice" else LEARN_JING
    return min(auto_batch(g.world, skill, lv), max(1, g.player.max_jing // jing_cost))


def _count(args: list[str]) -> tuple[int, str]:
    n, rest = split_count(args, MAX_REPEAT)
    return n, " ".join(rest)


def _study_args(args: list[str]) -> tuple[int | None, str]:
    """Return (None, name) when 'auto'/'挂机'/'自动' is given, else (times, name)."""
    if len(args) >= 2 and args[-1].lower() in AUTO_WORDS:
        return None, " ".join(args[:-1])
    if len(args) >= 2 and args[0].lower() in AUTO_WORDS:
        return None, " ".join(args[1:])
    return _count(args)


def _study(g: Game, skill: Skill, times: int, limit: int, limit_text: str, money: int = 0) -> tuple[int, str]:
    """Shared loop for learning from a teacher and reading a manual."""
    p = g.player
    done = 0
    for _ in range(times):
        lv = p.skills.get(skill.id, 0)
        if lv >= limit:
            reason = limit_text
        elif lv >= exp_cap(p.exp):
            reason = "你的实战经验不足，再学下去也领悟不了，先去江湖上历练历练吧。"
        elif p.jing < LEARN_JING:
            reason = "你精神不济，先歇一歇再学吧。"
        elif p.pot < LEARN_POT:
            reason = "你的潜能已经用完了，去江湖上多打几架，自然会有新的体会。"
        elif p.money < money:
            reason = "你身上的银两不够付学费了。"
        else:
            reason = ""
        if reason:
            return done, reason
        p.jing -= LEARN_JING
        p.pot -= LEARN_POT
        p.money -= money
        improve(g, skill, learn_gain(g.world, p, g.rng))
        done += 1
    return done, ""


def _level_text(p: Player, skill: Skill) -> str:
    return f"「{skill.name}」现在是 {p.skills.get(skill.id, 0)} 级。"


def can_teach(g: Game, m: Mob, skill_id: str) -> bool:
    """Whether teacher `m` is willing to teach `skill_id` to the player right now."""
    n = m.npc
    return (skill_id in n.teaches
            and g.check(n.teach_need)
            and g.check(n.teach_needs.get(skill_id, []))
            and (not n.sect or g.player.sect == n.sect))


def _match_teacher(g: Game, token: str) -> Mob | None:
    here = [m for m in g.mobs_here() if m.npc.teaches]
    for m in here:
        if token in (m.iid, m.npc.id, m.name) or (m.npc.title and token == m.npc.title):
            return m
    return next((m for m in here if token and (token in m.name or token in m.npc.title)), None)


def _practice_basic(w: World, p: Player, types: list[str]) -> Skill:
    best_t = max(types, key=lambda t: p.skills.get(w.basics[t], 0))
    return w.skills[w.basics[best_t]]


@command("learn", "学", "学习", "请教", help="向师父或教头学武功，例如「学 基本剑法 10」或「学 基本剑法 挂机」")
def learn(g: Game, args: list[str]) -> None:
    p = g.player
    times, name = _study_args(args)
    teacher = None
    skill = g.find_skill(name)
    if skill is None:
        tokens = name.split()
        if len(tokens) >= 2 and (picked := _match_teacher(g, tokens[0])):
            teacher = picked
            skill = g.find_skill(" ".join(tokens[1:]))
    if skill is None:
        g.say("学什么？例如：学 基本剑法 10（或：学 基本剑法 挂机）", "warn")
        return
    if teacher is not None:
        teachers = [teacher] if skill.id in teacher.npc.teaches else []
    else:
        teachers = [m for m in g.mobs_here() if skill.id in m.npc.teaches]
    if not teachers:
        g.say(f"{teacher.name}教不了你「{skill.name}」。" if teacher else f"这里没有人能教你「{skill.name}」。", "warn")
        return
    eligible = [m for m in teachers if can_teach(g, m, skill.id)]
    if eligible:
        t = max(eligible, key=lambda m: m.skills.get(skill.id, 0))
    else:
        same_sect = [m for m in teachers
                     if g.check(m.npc.teach_need) and (not m.npc.sect or p.sect == m.npc.sect)]
        t = same_sect[0] if same_sect else teachers[0]
        if not g.check(t.npc.teach_need):
            g.say(said(t.name, t.npc.verb, t.npc.refuse_text or "这门功夫，眼下还不能教你。"), "say")
            return
        if t.npc.sect and p.sect != t.npc.sect:
            g.say(f"{t.name}摇头道：「你并非本门弟子，本门功夫不能外传。」", "say")
            return
        refuse = (t.npc.teach_refuse.get(skill.id) or t.npc.refuse_text
                  or "这门功夫火候或资历未到，眼下还不能教你。")
        g.say(said(t.name, t.npc.verb, refuse), "say")
        return
    if times is None:
        _start_training(g, "learn", skill.id, f"向{t.name}学习「{skill.name}」", teacher=t.iid)
        return
    before = p.skills.get(skill.id, 0)
    done, reason = _study(g, skill, times, t.skills.get(skill.id, 0),
                          f"{t.name}的「{skill.name}」你已学得差不多了，往后要靠自己领悟。", t.npc.price)
    if done:
        fee = f"付了 {done * t.npc.price} 两学费，" if t.npc.price else ""
        g.say(f"你向{t.name}请教了 {done} 次「{skill.name}」，{fee}" + _level_text(p, skill),
              "gain" if p.skills[skill.id] > before else "info")
    if reason:
        g.say(reason, "warn")


def _book_title(name: str) -> str:
    return name if name.startswith("《") else f"《{name}》"


@command("read", "study", "研读", "读", help="研读秘籍，例如「研读 刀谱 10」或「研读 刀谱 挂机」")
def read(g: Game, args: list[str]) -> None:
    p = g.player
    times, name = _study_args(args)
    books = {i: n for i, n in p.inventory.items() if g.world.items[i].kind == "book"}
    book = g.find_item(books, name) if name else None
    if book is None:
        g.say("你身上没有这样的秘籍。", "warn")
        return
    title = _book_title(book.name)
    if book.need and not g.check(book.need):
        g.say(book.need_text or f"你翻开{title}细看，只觉其中法门艰深晦涩，以眼下的火候还参悟不透。", "warn")
        return
    skill = g.world.skills[book.skill]
    if times is None:
        _start_training(g, "read", book.id, f"研读{title}")
        return
    before = p.skills.get(skill.id, 0)
    done, reason = _study(g, skill, times, book.cap, f"{title}上的东西你都已经领会了。")
    if done:
        g.say(f"你翻开{book.name}研读了 {done} 遍。" + _level_text(p, skill),
              "gain" if p.skills[skill.id] > before else "info")
    if reason:
        g.say(reason, "warn")


def resolve_skill(g: Game, token: str) -> Skill | None:
    """A skill by id/name, or the skill enabled for a type given by id/name."""
    w, p = g.world, g.player
    for t, label in w.skill_types.items():
        if token in (t, label) and t in p.enabled:
            return w.skills[p.enabled[t]]
    return g.find_skill(token)


@command("practice", "练", "练习", help="练习已激发的武学，例如「练 剑法 10」或「练 剑法 挂机」")
def practice(g: Game, args: list[str]) -> None:
    p, w = g.player, g.world
    times, name = _study_args(args)
    skill = resolve_skill(g, name)
    if skill is None or skill.id not in p.skills:
        g.say("你不会这门武功。", "warn")
        return
    if skill.basic:
        g.say("基本功夫只能向人请教，自己埋头苦练是练不出来的。", "warn")
        return
    types = [t for t, s in p.enabled.items() if s == skill.id]
    if not types:
        g.say(f"你得先把「{skill.name}」激发了才能练习。", "warn")
        return
    if times is None:
        _start_training(g, "practice", skill.id, f"练习「{skill.name}」")
        return
    basic = _practice_basic(w, p, types)
    basic_lv = p.skills.get(basic.id, 0)
    before, done, reason = p.skills[skill.id], 0, ""
    for _ in range(times):
        lv = p.skills[skill.id]
        if lv >= basic_lv:
            reason = f"你的「{basic.name}」火候不够，再练「{skill.name}」也难有进境。"
        elif lv >= exp_cap(p.exp):
            reason = "你的实战经验不足，练来练去总是不得要领。"
        elif p.jing < PRACTICE_JING:
            reason = "你精神不济，练不下去了。"
        elif p.neili < PRACTICE_NEILI:
            reason = "你的内力不够，练不下去了。打坐可以恢复内力。"
        if reason:
            break
        p.jing -= PRACTICE_JING
        p.neili -= PRACTICE_NEILI
        improve(g, skill, 2 + basic_lv // 4 + g.rng.randint(0, 2))
        done += 1
    if done:
        g.say(f"你把「{skill.name}」练了 {done} 遍。" + _level_text(p, skill),
              "gain" if p.skills[skill.id] > before else "info")
    if reason:
        g.say(reason, "warn")


@command("enable", "激发", "jifa", help="把武学激发到基本功夫上，例如「激发 剑法 武功名」；「激发」查看当前")
def enable(g: Game, args: list[str]) -> None:
    p, w = g.player, g.world
    if not args:
        g.say("你目前激发的武功：", "room")
        for t, label in w.skill_types.items():
            name = w.skills[p.enabled[t]].name if t in p.enabled else "（无）"
            g.say(f"  {label}：{name}  有效 {eff(w, p, t)} 级")
        return
    type_ = next((t for t, label in w.skill_types.items() if args[0] in (t, label)), None)
    rest = " ".join(args[1:]) if type_ else " ".join(args)
    if type_ and rest in ("none", "无", "取消"):
        p.enabled.pop(type_, None)
        refresh(w, p)
        g.say(f"你不再激发任何{w.skill_types[type_]}。")
        return
    skill = g.find_skill(rest)
    if skill is None or skill.id not in p.skills:
        g.say("你不会这门武功。", "warn")
        return
    if skill.basic:
        g.say("基本功夫不需要激发。", "warn")
        return
    types = [type_] if type_ else skill.types
    if type_ and type_ not in skill.types:
        g.say(f"「{skill.name}」不能当作{w.skill_types[type_]}使用。", "warn")
        return
    for t in types:
        p.enabled[t] = skill.id
    refresh(w, p)
    g.say(f"你以「{skill.name}」作为" + "、".join(w.skill_types[t] for t in types) + "。")


@command("skills", "sk", "武功", help="查看自己会的武功", passive=True)
def skills_(g: Game, args: list[str]) -> None:
    p, w = g.player, g.world
    if not p.skills:
        g.say("你还什么武功都不会。", "dim")
        return
    g.say("你会的武功：", "room")
    for sid, lv in p.skills.items():
        s = w.skills[sid]
        used = [w.skill_types[t] for t, x in p.enabled.items() if x == sid]
        mark = f"（激发为{'、'.join(used)}）" if used else ""
        grade = w.grades[s.grade].name
        g.say(f"  {s.name}（{grade}）{lv} 级  进度 {p.points.get(sid, 0)}/{need_for(w, s, lv)}{mark}")


@command("apprentice", "拜师", "bai", help="拜某人为师")
def apprentice(g: Game, args: list[str]) -> None:
    p, w = g.player, g.world
    if not (m := g.need_target(args, "拜")):
        return
    n = m.npc
    if not n.master:
        g.say(f"{m.name}连连摆手：「不敢当，不敢当。」", "say")
        return
    if p.sect == n.sect:
        g.say(f"你已经是{w.sects[n.sect]}的弟子了。", "warn")
        return
    if p.sect:
        g.say(f"你已是{w.sects[p.sect]}弟子，岂可另投他门？", "warn")
        return
    if n.requires_item and n.requires_item not in p.inventory:
        g.say(f"{m.name}说道：{speech(n.refuse_text or '你与本门无缘，请回吧。')}", "say")
        return
    if n.requires_item:
        g.remove_item(n.requires_item)
        g.say(f"你恭恭敬敬地把{w.items[n.requires_item].name}呈给{m.name}。")
    p.sect, p.master = n.sect, n.id
    if n.accept_text:
        g.say(f"{m.name}说道：{speech(n.accept_text)}", "say")
    g.say(f"恭喜你成为{w.sects[n.sect]}弟子，师父是{m.name}！", "gain")
    if n.gift:
        g.add_item(n.gift)
        g.say(f"{m.name}送给你一件{w.items[n.gift].name}。", "gain")


@command("meditate", "打坐", "dazuo", help="打坐运功，恢复内力并慢慢提高内力上限")
def meditate(g: Game, args: list[str]) -> None:
    p, w = g.player, g.world
    if g.fighting:
        g.say("战斗中怎能打坐！", "warn")
        return
    cap = neili_cap(w, p)
    if cap <= 0:
        g.say("你还不会内功，打坐也只是枯坐而已。先去学点「基本内功」吧。", "warn")
        return
    p.meditating = True
    g.med_gain = 0
    g.med_idle = p.neili >= p.max_neili >= cap
    if g.med_idle:                         # nothing to gain, but sitting still has its uses (奇遇)
        g.say("你的内力已满，内功修为也到了瓶颈，便只盘膝静坐，收摄心神……", "dim")
    else:
        g.say("你盘膝坐下，闭目调息，运起内功……", "dim")


def meditate_tick(g: Game) -> None:
    p = g.player
    g.run_events("meditate")
    cap = neili_cap(g.world, p)
    p.neili += meditate_rate(g.world, p)
    if p.neili >= p.max_neili:
        gain = min(max(0, cap - p.max_neili), 1 + eff(g.world, p, "force") // 10)
        p.max_neili += gain
        g.med_gain += gain
        p.neili = p.max_neili
        if p.max_neili >= cap and not g.med_idle and not g.training:     # full, and nothing more to gain
            stop_meditation(g, "你的内功修为已到瓶颈，再坐下去也没有长进了。")


def stop_meditation(g: Game, reason: str = "") -> None:
    g.player.meditating = False
    gain = f"内力上限增加了 {g.med_gain} 点。" if g.med_gain else ""
    g.say(f"{reason}你缓缓收功，站了起来。{gain}", "gain" if gain else "dim")
    g.med_gain = 0


def _start_training(g: Game, mode: str, target: str, label: str, teacher: str = "") -> None:
    if g.fighting:
        g.say("战斗中没法挂机修习！", "warn")
        return
    g.training = (mode, target)
    g.train_teacher = teacher
    w = g.world
    skill = w.skills[w.items[target].skill] if mode == "read" else w.skills[target]
    speed = auto_speed(g, mode, skill)
    g.say(f"你开始挂机{label}（时间加速 {speed}倍速）——精神足够时会自动修习，直至上限或潜能用尽。（点「停止挂机」或任意行动即可停止）", "dim")
    train_tick(g)


def _auto_study(g: Game, skill: Skill, limit: int, limit_text: str, money: int, verb: str) -> None:
    p = g.player
    before = p.skills.get(skill.id, 0)
    stop_reason = ""
    for _ in range(auto_batch(g.world, skill, before)):
        lv = p.skills.get(skill.id, 0)
        if lv >= limit:
            stop_reason = limit_text
        elif lv >= exp_cap(p.exp):
            stop_reason = "你的实战经验不足，再学下去也领悟不了，先去江湖上历练历练吧。"
        elif p.pot < LEARN_POT:
            stop_reason = "你的潜能已经用完了，去江湖上多打几架，自然会有新的体会。"
        elif p.money < money:
            stop_reason = "你身上的银两不够付学费了。"
        elif p.jing < LEARN_JING:
            break
        if stop_reason:
            break
        p.jing -= LEARN_JING
        p.pot -= LEARN_POT
        p.money -= money
        improve(g, skill, learn_gain(g.world, p, g.rng))
    if p.skills.get(skill.id, 0) > before:
        g.say(f"挂机{verb}：「{skill.name}」升到了 {p.skills[skill.id]} 级！", "gain")
    if stop_reason:
        stop_training(g, stop_reason)


def train_tick(g: Game) -> None:
    if not g.training:
        return
    mode, target = g.training
    p, w = g.player, g.world
    if mode == "learn":
        skill = w.skills[target]
        if g.train_teacher:
            m = g.mobs.get(g.train_teacher)
            teachers = [m] if m is not None and m.room == p.room and g.present(m) and can_teach(g, m, target) else []
        else:
            teachers = [m for m in g.mobs_here() if can_teach(g, m, target)]
        if not teachers:
            stop_training(g, f"这里已经没有人能教你「{skill.name}」了。")
            return
        t = max(teachers, key=lambda m: m.skills.get(target, 0))
        _auto_study(g, skill, t.skills.get(target, 0),
                    f"{t.name}的「{skill.name}」你已学得差不多了，往后要靠自己领悟。", t.npc.price, "学习")
    elif mode == "read":
        if not p.inventory.get(target) or target not in w.items or w.items[target].kind != "book":
            stop_training(g, "你身上已经没有那本秘籍了。")
            return
        book = w.items[target]
        title = _book_title(book.name)
        if book.need and not g.check(book.need):
            stop_training(g, book.need_text or f"{title}太过艰深，眼下参悟不透。")
            return
        _auto_study(g, w.skills[book.skill], book.cap, f"{title}上的东西你都已经领会了。", 0, "研读")
    elif mode == "practice":
        skill = w.skills[target]
        types = [t for t, s in p.enabled.items() if s == target]
        if target not in p.skills or not types:
            p.meditating = False
            stop_training(g, f"你已经不再激发「{skill.name}」。")
            return
        if p.meditating:
            if p.neili < max(p.max_neili, PRACTICE_NEILI):
                return
            p.meditating = False
            g.med_gain = 0
            g.say(f"内力已复，继续挂机练习「{skill.name}」……", "dim")
        basic = _practice_basic(w, p, types)
        basic_lv = p.skills.get(basic.id, 0)
        before = p.skills[target]
        stop_reason = ""
        for _ in range(auto_batch(w, skill, before)):
            lv = p.skills[target]
            if lv >= basic_lv:
                stop_reason = f"你的「{basic.name}」火候不够，再练「{skill.name}」也难有进境。"
            elif lv >= exp_cap(p.exp):
                stop_reason = "你的实战经验不足，练来练去总是不得要领。"
            elif p.neili < PRACTICE_NEILI:
                if neili_cap(w, p) >= PRACTICE_NEILI:
                    p.meditating = True
                    g.med_gain = 0
                    g.med_idle = False
                    g.say("内力耗尽，暂且盘膝打坐调息，待内力回满后再继续练习……", "dim")
                    break
                if neili_regen(w, p) <= 0:
                    stop_reason = "你的内力不够，练不下去了。先学点内功并打坐提升内力上限吧。"
                break
            elif p.jing < PRACTICE_JING:
                break
            if stop_reason:
                break
            p.jing -= PRACTICE_JING
            p.neili -= PRACTICE_NEILI
            improve(g, skill, 2 + basic_lv // 4 + g.rng.randint(0, 2))
        if p.skills[target] > before:
            g.say(f"挂机练习：「{skill.name}」升到了 {p.skills[target]} 级！", "gain")
        if stop_reason:
            stop_training(g, stop_reason)


def stop_training(g: Game, reason: str = "") -> None:
    if not g.training:
        return
    mode, target = g.training
    g.training = None
    g.train_teacher = ""
    w, p = g.world, g.player
    skill = w.skills[w.items[target].skill] if mode == "read" else w.skills[target]
    prefix = f"{reason}" if reason else ""
    g.say(f"{prefix}挂机修习结束，{_level_text(p, skill)}", "warn" if reason else "dim")


def training_speed(g: Game) -> int:
    if not g.training:
        return 0
    mode, target = g.training
    w = g.world
    skill = w.skills[w.items[target].skill] if mode == "read" else w.skills[target]
    return auto_speed(g, mode, skill)


def training_status(g: Game) -> str:
    if not g.training:
        return ""
    mode, target = g.training
    w, p = g.world, g.player
    if mode == "read":
        book = w.items[target]
        skill = w.skills[book.skill]
        return f"正在挂机研读{_book_title(book.name)}（{p.skills.get(skill.id, 0)}/{book.cap} 级）……"
    skill = w.skills[target]
    lv = p.skills.get(target, 0)
    if mode == "practice" and p.meditating:
        return f"正在挂机练习「{skill.name}」（{lv} 级，打坐回内中）……"
    verb = "学习" if mode == "learn" else "练习"
    return f"正在挂机{verb}「{skill.name}」（{lv} 级）……"


@command("stop", "停", "停止", "收功", help="停止当前的挂机修习或打坐", passive=True)
def stop_cmd(g: Game, args: list[str]) -> None:
    stopped = False
    if g.training:
        stop_training(g)
        stopped = True
    if g.player.meditating:
        stop_meditation(g)
        stopped = True
    if not stopped:
        g.say("你眼下没有在打坐或挂机修习。", "dim")
