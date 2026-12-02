"""Tick-driven combat: one round per tick, performs (绝招) on demand, fleeing, death and loot."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .commands import command
from .model import Actor, Apply, Mob, Skill
from .skills import (FIGHT_SHARE, PERFORM_SHARE, active_skill, attack_type, attr, eff, enabled_skills, fight_gain,
                     refresh, stop_meditation, stop_training, trait, unlocked)

if TYPE_CHECKING:
    from .game import Game

BODY_PARTS = ["头部", "颈部", "胸口", "后心", "左肩", "右肩", "左臂", "右臂",
              "腰间", "小腹", "左腿", "右腿"]
# Dodge and parry texts are told from the defender's side: $N is the defender, $n the attacker.
DODGES = ["$N身形一侧，堪堪避了开去。", "$N向后一纵，躲过了这一招。", "$N脚下一滑，闪到了一旁。"]
PARRY = "$N举臂一格，卸去了几分力道，"
WOUNDS = [  # (fraction of max hp, text)
    (0.03, "结果只是擦破了一点皮。"),
    (0.08, "结果造成一处瘀青。"),
    (0.15, "结果「噗」的一声，$n退了两步。"),
    (0.25, "结果$n闷哼一声，显然受了内伤！"),
    (9.99, "结果$n「哇」地喷出一大口鲜血！"),
]
NPC_PERFORM_CHANCE = 0.3
PERFORM_HIT_BONUS = 0.25    # performs are harder to dodge than plain attacks
STUN_HIT_BONUS = 0.25       # a stunned defender is much easier to hit
RARE = 0.1          # loot below this chance is announced as a rare find


def _name(g: Game, a: Actor) -> str:
    return "你" if a is g.player else a.name


def fmt(g: Game, text: str, a: Actor, d: Actor) -> str:
    w = g.world.items[a.weapon].name if a.weapon else "双手"
    return (text.replace("$N", _name(g, a)).replace("$n", _name(g, d))
            .replace("$w", w).replace("$l", g.rng.choice(BODY_PARTS)))


def power(g: Game, a: Actor) -> int:
    w = g.world
    return (eff(w, a, attack_type(w, a)) + eff(w, a, "dodge") + eff(w, a, "parry")
            + attr(w, a, "str") + attr(w, a, "dex") + a.max_hp // 10)


def compare(g: Game, m: Mob) -> str:
    r = power(g, m) / max(1, power(g, g.player))
    for limit, text in [(0.5, "看起来不堪一击。"), (0.8, "看起来武功不如你。"),
                        (1.25, "看起来和你不相上下。"), (2.0, "看起来武功比你高。")]:
        if r < limit:
            return m.name + text
    return m.name + "看起来武功比你高出许多，最好别去招惹。"


def add_effect(g: Game, a: Actor, d: Actor, ap: Apply) -> str:
    """Roll for one Apply from a against d; return a note like "（鬼面：流血×2）" or ""."""
    if g.rng.random() >= ap.chance:
        return ""
    target, e = (a if ap.on_self else d), g.world.effects[ap.effect]
    stacks = min(e.max, target.effects.get(e.id, [0])[0] + ap.stacks)
    target.effects[e.id] = [stacks, e.rounds]
    return f"（{_name(g, target)}：{e.name}×{stacks}）"


def _apply_effects(g: Game, a: Actor, d: Actor, applies: list[Apply]) -> str:
    """Apply a batch of effects, keeping only the final stack note for each triggered (target, effect)."""
    notes: dict[tuple[bool, str], str] = {}
    for ap in applies:
        if (note := add_effect(g, a, d, ap)):
            notes[(ap.on_self, ap.effect)] = note
    return "".join(notes.values())


def clear_effects(a: Actor) -> None:
    """States and the once-per-fight revive last only as long as the fight."""
    a.effects, a.revived = {}, False


def _revive(g: Game, a: Actor) -> None:
    if a.hp <= 0 and not a.revived and (share := trait(g.world, a, "revive")):
        a.revived, a.hp = True, int(a.max_hp * share)
        g.say(fmt(g, "$N眼看就要倒下，丹田中忽有一股真气涌起，竟又稳住了身形！", a, a)
              + f"（气血回复到 {a.hp}）", "gain")


def _effects_round(g: Game, a: Actor) -> None:
    """Harmful states bite at the start of each round, then every state wears off a little."""
    w = g.world
    dots = [(w.effects[e], w.effects[e].dot * n) for e, (n, _) in a.effects.items() if w.effects[e].dot > 0]
    if dots:
        dmg = sum(d for _, d in dots)
        a.hp -= dmg
        text = "；".join(fmt(g, ef.tick_text or "$N伤势发作", a, a) for ef, _ in dots)
        g.say(text + f"。（气血 -{dmg}）", "combat")
        _revive(g, a)
    a.effects = {e: [n, r - 1] for e, (n, r) in a.effects.items() if r > 1}


def strike(g: Game, a: Actor, d: Actor, mult: float = 1.0, skill: Skill | None = None,
           hit_bonus: float = 0.0) -> bool:
    """One attack from a to d, reported as one combat line. Returns True if the blow landed."""
    w, rng = g.world, g.rng
    t = attack_type(w, a)
    skill = skill or active_skill(w, a, t)
    moves = a.npc.moves if isinstance(a, Mob) and a.npc.moves else skill.moves
    move = rng.choice([mv for mv in moves if mv.type in ("", t)] or moves)
    text = fmt(g, move.text, a, d)
    ap = eff(w, a, t) * 2 + attr(w, a, "str")
    dp = eff(w, d, "dodge") * 2 + attr(w, d, "dex")
    hit = (min(0.9, max(0.15, ap / (ap + dp))) + trait(w, a, "hit") - trait(w, d, "evade")
           + hit_bonus + (STUN_HIT_BONUS if d.stun else 0.0))
    if rng.random() > min(0.95, max(0.05, hit)):
        dodge = active_skill(w, d, "dodge").dodge_text
        g.say(text + "，" + fmt(g, dodge if dodge and rng.random() < 0.7 else rng.choice(DODGES), d, a), "combat")
        return False
    dmg = (rng.randint(move.power // 2, move.power) + attr(w, a, "str") // 4 + eff(w, a, t) // 3
           + eff(w, a, "force") // 4 + (w.items[a.weapon].damage if a.weapon else 0))
    pp = eff(w, d, "parry") * 2 + attr(w, d, "dex") // 2
    parried = rng.random() < max(0.0, min(0.5, pp / (pp + ap) - 0.2))
    if parried:
        dmg //= 2
        parry = active_skill(w, d, "parry").parry_text
        text += "，" + fmt(g, parry + "，" if parry else PARRY, d, a)
    else:
        text += "，"
    if rng.random() < trait(w, a, "crit"):
        dmg = dmg * 3 // 2
        text += "这一招正中要害，"
    dmg = max(1, int(dmg * mult * (1 + trait(w, a, "power"))) - (w.items[d.armor].defense if d.armor else 0))
    dmg = max(1, int(dmg * (1 - max(-0.5, min(0.5, trait(w, d, "guard"))))))
    if (absorbed := min(d.neili, int(dmg * min(0.8, trait(w, d, "absorb"))))) > 0:
        d.neili -= absorbed
        dmg = max(1, dmg - absorbed)
        text += fmt(g, "$N护体真气一震，化去了几分力道，", d, a)
    d.hp -= dmg
    wound = next(text for f, text in WOUNDS if dmg <= f * d.max_hp)
    weapon_on_hit = w.items[a.weapon].on_hit if a.weapon else []
    on_hit = [*skill.on_hit, *(x for st in unlocked(a, skill) for x in st.on_hit),
              *weapon_on_hit, *(a.npc.on_hit if isinstance(a, Mob) else [])]
    g.say(text + fmt(g, wound, a, d) + _apply_effects(g, a, d, on_hit), "combat")
    _revive(g, d)
    if d.hp > 0:
        on_hurt = [*(x for s in enabled_skills(w, d)
                     for x in (*s.on_hurt, *(y for st in unlocked(d, s) for y in st.on_hurt))),
                   *(x for iid in (d.weapon, d.armor) if iid for x in w.items[iid].on_hurt)]
        if on_hurt and (notes := _apply_effects(g, d, a, on_hurt)):
            g.say(notes, "combat")
    return True


def _performs(g: Game, a: Actor) -> list[Skill]:
    w = g.world
    return [w.skills[s] for s in dict.fromkeys(a.enabled.values()) if w.skills[s].perform]


def usable_performs(g: Game) -> list[Skill]:
    """Performs the player could use right now (ignoring neili and cooldown)."""
    p, w = g.player, g.world
    t = attack_type(w, p)
    return [s for s in _performs(g, p)
            if s.perform.self_only or (g.fighting and p.enabled.get(t) == s.id)]


def do_perform(g: Game, a: Actor, d: Actor | None, skill: Skill) -> None:
    pf, w = skill.perform, g.world
    a.neili -= pf.cost
    a.cooldowns[skill.id] = pf.cooldown
    g.say(fmt(g, pf.text, a, d or a), "combat")
    if pf.self_only:
        hp, neili = a.hp, a.neili
        heal = pf.heal + eff(w, a, "force") * 2 if pf.heal else 0
        a.hp = min(a.max_hp, a.hp + heal + a.max_hp * pf.heal_pct // 100)
        a.neili = min(a.max_neili, a.neili + a.max_neili * pf.neili_pct // 100)
        gains = [f"气血 +{a.hp - hp}" if a.hp > hp else "", f"内力 +{a.neili - neili}" if a.neili > neili else ""]
        harmful = [e for e in a.effects if not w.effects[e].buff]
        if pf.cleanse and (a.stun or harmful):
            a.stun = 0
            a.effects = {e: v for e, v in a.effects.items() if e not in harmful}
            gains.append("伤势尽去" if harmful else "神志一清")
        if any(gains):
            g.say(f"{_name(g, a)}的气色好了许多。（{'，'.join(x for x in gains if x)}）", "gain")
        _perform_applies(g, a, a, pf.apply)
        return
    mult = pf.mult
    stacks = a.effects.get(pf.scale_effect, [0])[0] if pf.scale_effect else 0
    if stacks:
        mult = pf.mult + pf.scale_mult * stacks
        ef_name = w.effects[pf.scale_effect].name
        if pf.consume_effect:
            g.say(f"（{_name(g, a)}尽数引动「{ef_name}」×{stacks}，威势骤增！）", "combat")
        else:
            g.say(f"（{_name(g, a)}借「{ef_name}」×{stacks}催动绝招，威势骤增！）", "combat")
    landed = False
    for _ in range(pf.hits):
        if strike(g, a, d, mult, skill, hit_bonus=PERFORM_HIT_BONUS):
            landed = True
        if d.hp <= 0:
            break
    if stacks and pf.consume_effect and landed:
        a.effects.pop(pf.scale_effect, None)
    if d.hp <= 0:
        return
    if pf.stun:
        d.stun = pf.stun
        g.say(f"{_name(g, d)}被打得晕头转向！", "combat")
    _perform_applies(g, a, d, pf.apply)


def _perform_applies(g: Game, a: Actor, d: Actor, applies: list[Apply]) -> None:
    if (notes := _apply_effects(g, a, d, applies)):
        g.say(notes, "combat")


def run_round(g: Game) -> None:
    p = g.player
    enemies = [g.mobs[i] for i in g.fighting if g.mobs[i].alive and g.mobs[i].room == p.room]
    g.fighting = [m.iid for m in enemies]
    if not enemies:
        return
    for x in [p, *enemies]:
        _effects_round(g, x)
    if p.hp <= 0:
        _player_down(g)
        return
    _check_dead(g)
    if not (enemies := [m for m in enemies if m.alive]):
        return
    target = enemies[0]
    if p.stun:
        p.stun -= 1
        g.say("你眼冒金星，一时回不过神来。", "combat")
    else:
        strike(g, p, target)
    fight_gain(g, [attack_type(g.world, p), "dodge", "parry", "force"], FIGHT_SHARE)
    _check_dead(g)
    for m in enemies:
        if not m.alive:
            continue
        if m.stun:
            m.stun -= 1
            g.say(f"{m.name}眼冒金星，一时回不过神来。", "combat")
            continue
        ready = [s for s in _performs(g, m) if not m.cooldowns.get(s.id) and m.neili >= s.perform.cost
                 and (not s.perform.self_only or m.hp < m.max_hp // 2)]
        if ready and g.rng.random() < NPC_PERFORM_CHANCE:
            do_perform(g, m, p, g.rng.choice(ready))
        else:
            strike(g, m, p)
        if p.hp <= 0:
            _player_down(g)
            return


def _check_dead(g: Game) -> None:
    p, w = g.player, g.world
    beaten = False
    for iid in list(g.fighting):
        m = g.mobs[iid]
        n = m.npc
        if m.hp > max(0, int(m.max_hp * n.flee_at)):
            continue
        m.alive, m.respawn_in, beaten = False, n.respawn, True
        g.fighting.remove(iid)
        g.set_flag(f"kill:{n.id}")
        if n.last_words:
            g.say(fmt(g, n.last_words, m, p), "say")
        g.say(fmt(g, n.defeat or "$N晃了两晃，扑通一声倒在地上，再也起不来了。", m, p), "combat")
        p.exp += n.exp
        p.pot += n.pot
        refresh(w, p)                      # more experience, more 精神
        g.say(f"你获得了 {n.exp} 点经验、{n.pot} 点潜能。", "gain")
        if n.money:
            silver = g.rng.randint(n.money // 2, n.money)
            p.money += silver
            g.say(f"你从{m.name}身上搜出 {silver} 两银子。", "gain")
        here = g.ground.setdefault(m.room, {})
        for item, chance in n.loot:
            if not g.check(n.loot_need.get(item, [])):
                continue
            if w.items[item].unique and g.unique_taken(item):
                continue
            if g.rng.random() < chance:
                here[item] = here.get(item, 0) + 1
                rare = "这可是难得一见的东西！" if chance < RARE else ""
                g.say(f"{m.name}身上掉出了{w.items[item].name}。{rare}", "gain")
    if beaten and not g.fighting:          # the last one here is down: what is there to see now
        g.run_events("won")


def _player_down(g: Game) -> None:
    p, w = g.player, g.world
    g.fighting = []
    clear_effects(p)
    lost = p.exp // 20
    p.exp -= lost
    refresh(w, p)
    p.room = w.area_respawn.get(g.room.area, w.respawn)
    p.hp, p.stun = max(1, p.max_hp // 3), 0
    g.say("你只觉眼前一黑，什么都不知道了……", "warn")
    g.say(f"不知过了多久，你悠悠醒转，发现自己躺在「{g.room.name}」里。（经验 -{lost}）", "warn")


def engage(g: Game, m: Mob) -> None:
    """The fight with m begins: weak spots of m the player knows of tell from the start."""
    g.fighting.append(m.iid)
    for wk in m.npc.weak:
        if g.check(wk.need):
            notes = "".join(add_effect(g, g.player, m, ap) for ap in wk.apply)
            g.say(fmt(g, wk.text, g.player, m) + notes, "gain")


def on_enter(g: Game, mobs: list[Mob]) -> None:
    """Aggressive mobs attack the player on sight. A fight with someone met only once is part
    of the story: it waits, so what is said can be read, until the player strikes first."""
    before = list(g.fighting)
    attackers = [m for m in mobs if m.alive and m.npc.aggressive and m.iid not in g.fighting]
    for m in sorted(attackers, key=lambda m: m.max_hp):     # the small fry first, the leader speaks last
        if g.player.meditating:
            stop_meditation(g)
        if g.training:
            stop_training(g)
        g.say(fmt(g, m.npc.greet or "$N一言不发，向$n扑了过来！", m, g.player), "combat")
        engage(g, m)
    g.fighting = before + [m.iid for m in attackers]       # yet the leader is the one you face
    fresh = not before
    if fresh and attackers:
        g.held = any(m.npc.once for m in attackers)
        if g.held:
            foe = max(attackers, key=lambda m: m.max_hp)
            g.say(f"（{foe.name}摆开了架势，等着你出手。准备好了就「动手」；"
                  "没准备好，现在「逃跑」一定走得掉。）", "warn")


@command("kill", "attack", "k", "杀", "动手", "攻击", help="和某人动手")
def kill(g: Game, args: list[str]) -> None:
    if not args and g.fighting:          # 「动手」 alone: whoever is fighting you
        args = [g.fighting[0]]
    if not (m := g.need_target(args, "攻击")):
        return
    if not m.npc.can_fight:
        g.say(f"你不能对{m.name}动手。", "warn")
        return
    if g.held:                          # a story fight starts with the player's first blow
        g.held = False
        if m.iid in g.fighting:
            g.fighting.remove(m.iid)
            g.fighting.insert(0, m.iid)
            g.say(f"你对着{m.name}大喝一声：「看招！」", "combat")
            return
    if m.iid in g.fighting:
        if g.fighting[0] == m.iid:
            g.say(f"你已经在和{m.name}交手了。", "warn")
        else:                           # in a fight with several: turn on this one
            g.fighting.remove(m.iid)
            g.fighting.insert(0, m.iid)
            g.say(f"你转身攻向{m.name}！", "combat")
        return
    g.say(f"你对着{m.name}大喝一声：「看招！」", "combat")
    engage(g, m)


@command("perform", "pfm", "绝招", help="施展绝招，例如「绝招」或「绝招 武功名」")
def perform(g: Game, args: list[str]) -> None:
    p = g.player
    choices = usable_performs(g)
    token = " ".join(args)
    if token:
        skill = next((s for s in choices if token in (s.id, s.name, s.perform.name)), None)
    else:
        skill = next((s for s in choices if not p.cooldowns.get(s.id) and p.neili >= s.perform.cost),
                     choices[0] if choices else None)
    if skill is None:
        g.say("你现在没有可以施展的绝招。" if not g.fighting else "你现在用不出这样的绝招。", "warn")
        return
    pf = skill.perform
    if (cd := p.cooldowns.get(skill.id)):
        g.say(f"「{pf.name}」还要再等 {cd} 回合才能施展。", "warn")
        return
    if p.neili < pf.cost:
        g.say(f"你的内力不够，施展不出「{pf.name}」。（需要 {pf.cost} 点）", "warn")
        return
    target = next((g.mobs[i] for i in g.fighting), None)
    if target and not pf.self_only:     # opening a story fight with a perform starts it
        g.held = False
    do_perform(g, p, target, skill)
    if target:                          # a perform shown off with nobody to fight teaches nothing
        fight_gain(g, [t for t in skill.types if p.enabled.get(t) == skill.id][:1], PERFORM_SHARE)
    _check_dead(g)


@command("flee", "逃跑", "逃", help="战斗中逃跑")
def flee(g: Game, args: list[str]) -> None:
    p, w = g.player, g.world
    if not g.fighting:
        g.say("你又没在打架，逃什么？", "warn")
        return
    enemy = max((eff(w, g.mobs[i], "dodge") * 2 + attr(w, g.mobs[i], "dex") for i in g.fighting))
    mine = eff(w, p, "dodge") * 2 + attr(w, p, "dex")
    if not g.held and g.rng.random() > min(0.85, max(0.15, 0.4 + (mine - enemy) / 100)):
        g.say("你想要逃跑，却被缠住了，脱身不得！", "warn")
        return
    exits = [dest for d, dest in g.room.exits.items() if g.open(d)]
    dest = g.last_room if g.last_room in exits else g.rng.choice(exits)
    g.fighting, g.held = [], False
    g.last_room, p.room = p.room, dest
    g.say(f"你瞅准空子，转身就跑，一口气逃到了「{g.room.name}」。", "warn")
    on_enter(g, g.mobs_here())
