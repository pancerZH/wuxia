// Tick-driven combat: one round per tick, performs (绝招) on demand, fleeing, death and loot.
// A port of wuxia/engine/combat.py.

import { command } from "./commands.js";
import { get, selfOnly } from "./model.js";
import { div, maxBy, unique } from "./py.js";
import {
  FIGHT_SHARE, PERFORM_SHARE, activeSkill, attackType, attr, eff, enabledSkills, fightGain, refresh,
  stopMeditation, stopTraining, trait, unlocked,
} from "./skills.js";

const BODY_PARTS = ["头部", "颈部", "胸口", "后心", "左肩", "右肩", "左臂", "右臂", "腰间", "小腹", "左腿", "右腿"];
// Dodge and parry texts are told from the defender's side: $N is the defender, $n the attacker.
const DODGES = ["$N身形一侧，堪堪避了开去。", "$N向后一纵，躲过了这一招。", "$N脚下一滑，闪到了一旁。"];
const PARRY = "$N举臂一格，卸去了几分力道，";
const WOUNDS = [  // [fraction of max hp, text]
  [0.03, "结果只是擦破了一点皮。"],
  [0.08, "结果造成一处瘀青。"],
  [0.15, "结果「噗」的一声，$n退了两步。"],
  [0.25, "结果$n闷哼一声，显然受了内伤！"],
  [9.99, "结果$n「哇」地喷出一大口鲜血！"],
];
const NPC_PERFORM_CHANCE = 0.3;
const PERFORM_HIT_BONUS = 0.25;  // performs are harder to dodge than plain attacks
const STUN_HIT_BONUS = 0.25;     // a stunned defender is much easier to hit
const RARE = 0.1;  // loot below this chance is announced as a rare find

const nameOf = (g, a) => (a === g.player ? "你" : a.name);

export function fmt(g, text, a, d) {
  const w = a.weapon ? g.world.items[a.weapon].name : "双手";
  // Python's str.replace evaluates its arguments first, so the body part is drawn even when unused.
  const part = g.rng.choice(BODY_PARTS);
  return text.replaceAll("$N", nameOf(g, a)).replaceAll("$n", nameOf(g, d)).replaceAll("$w", w).replaceAll("$l", part);
}

export function power(g, a) {
  const w = g.world;
  return eff(w, a, attackType(w, a)) + eff(w, a, "dodge") + eff(w, a, "parry")
    + attr(w, a, "str") + attr(w, a, "dex") + div(a.max_hp, 10);
}

export function compare(g, m) {
  const r = power(g, m) / Math.max(1, power(g, g.player));
  for (const [limit, text] of [[0.5, "看起来不堪一击。"], [0.8, "看起来武功不如你。"],
    [1.25, "看起来和你不相上下。"], [2.0, "看起来武功比你高。"]]) {
    if (r < limit) return m.name + text;
  }
  return m.name + "看起来武功比你高出许多，最好别去招惹。";
}

/** Roll for one Apply from a against d; return a note like "（鬼面：流血×2）" or "". */
export function addEffect(g, a, d, ap) {
  if (g.rng.random() >= ap.chance) return "";
  const target = ap.on_self ? a : d, e = g.world.effects[ap.effect];
  const stacks = Math.min(e.max, get(target.effects, e.id, [0])[0] + ap.stacks);
  target.effects[e.id] = [stacks, e.rounds];
  return `（${nameOf(g, target)}：${e.name}×${stacks}）`;
}

/** Apply a batch of effects, keeping only the final stack note for each triggered (target, effect). */
function applyEffects(g, a, d, applies) {
  const notes = new Map();
  for (const ap of applies) {
    const note = addEffect(g, a, d, ap);
    if (note) notes.set(`${ap.on_self ? 1 : 0}:${ap.effect}`, note);
  }
  return [...notes.values()].join("");
}

/** States and the once-per-fight revive last only as long as the fight. */
export function clearEffects(a) {
  a.effects = {};
  a.revived = false;
}

function revive(g, a) {
  const share = a.hp <= 0 && !a.revived ? trait(g.world, a, "revive") : 0;
  if (share) {
    a.revived = true;
    a.hp = Math.trunc(a.max_hp * share);
    g.say(fmt(g, "$N眼看就要倒下，丹田中忽有一股真气涌起，竟又稳住了身形！", a, a) + `（气血回复到 ${a.hp}）`, "gain");
  }
}

/** Harmful states bite at the start of each round, then every state wears off a little. */
function effectsRound(g, a) {
  const w = g.world;
  const dots = Object.entries(a.effects)
    .map(([e, [n]]) => [w.effects[e], w.effects[e].dot * n])
    .filter(([ef]) => ef.dot > 0);
  if (dots.length) {
    const dmg = dots.reduce((s, [, d]) => s + d, 0);
    a.hp -= dmg;
    const text = dots.map(([ef]) => fmt(g, ef.tick_text || "$N伤势发作", a, a)).join("；");
    g.say(text + `。（气血 -${dmg}）`, "combat");
    revive(g, a);
  }
  a.effects = Object.fromEntries(Object.entries(a.effects).filter(([, [, r]]) => r > 1).map(([e, [n, r]]) => [e, [n, r - 1]]));
}

/** One attack from a to d, reported as one combat line. Returns true if the blow landed. */
export function strike(g, a, d, mult = 1.0, skill = null, hitBonus = 0) {
  const w = g.world, rng = g.rng;
  const t = attackType(w, a);
  skill = skill || activeSkill(w, a, t);
  const moves = a.npc && a.npc.moves.length ? a.npc.moves : skill.moves;
  const fitting = moves.filter((mv) => mv.type === "" || mv.type === t);
  const move = rng.choice(fitting.length ? fitting : moves);
  let text = fmt(g, move.text, a, d);
  const ap = eff(w, a, t) * 2 + attr(w, a, "str");
  const dp = eff(w, d, "dodge") * 2 + attr(w, d, "dex");
  const hit = Math.min(0.9, Math.max(0.15, ap / (ap + dp))) + trait(w, a, "hit") - trait(w, d, "evade")
    + hitBonus + (d.stun ? STUN_HIT_BONUS : 0);
  if (rng.random() > Math.min(0.95, Math.max(0.05, hit))) {
    const dodge = activeSkill(w, d, "dodge").dodge_text;
    g.say(text + "，" + fmt(g, dodge && rng.random() < 0.7 ? dodge : rng.choice(DODGES), d, a), "combat");
    return false;
  }
  let dmg = rng.randint(div(move.power, 2), move.power) + div(attr(w, a, "str"), 4) + div(eff(w, a, t), 3)
    + div(eff(w, a, "force"), 4) + (a.weapon ? w.items[a.weapon].damage : 0);
  const pp = eff(w, d, "parry") * 2 + div(attr(w, d, "dex"), 2);
  const parried = rng.random() < Math.max(0.0, Math.min(0.5, pp / (pp + ap) - 0.2));
  if (parried) {
    dmg = div(dmg, 2);
    const parry = activeSkill(w, d, "parry").parry_text;
    text += "，" + fmt(g, parry ? parry + "，" : PARRY, d, a);
  } else {
    text += "，";
  }
  if (rng.random() < trait(w, a, "crit")) {
    dmg = div(dmg * 3, 2);
    text += "这一招正中要害，";
  }
  dmg = Math.max(1, Math.trunc(dmg * mult * (1 + trait(w, a, "power")))) - (d.armor ? w.items[d.armor].defense : 0);
  dmg = Math.max(1, Math.trunc(dmg * (1 - Math.max(-0.5, Math.min(0.5, trait(w, d, "guard"))))));
  const absorbed = Math.min(d.neili, Math.trunc(dmg * Math.min(0.8, trait(w, d, "absorb"))));
  if (absorbed > 0) {
    d.neili -= absorbed;
    dmg = Math.max(1, dmg - absorbed);
    text += fmt(g, "$N护体真气一震，化去了几分力道，", d, a);
  }
  d.hp -= dmg;
  const wound = WOUNDS.find(([f]) => dmg <= f * d.max_hp)[1];
  const weaponOnHit = a.weapon ? (w.items[a.weapon].on_hit || []) : [];
  const onHit = [...skill.on_hit, ...unlocked(a, skill).flatMap((st) => st.on_hit), ...weaponOnHit, ...(a.npc ? a.npc.on_hit : [])];
  const woundText = fmt(g, wound, a, d);
  g.say(text + woundText + applyEffects(g, a, d, onHit), "combat");
  revive(g, d);
  if (d.hp > 0) {
    const onHurt = [
      ...enabledSkills(w, d).flatMap((s) => [...(s.on_hurt || []), ...unlocked(d, s).flatMap((st) => st.on_hurt || [])]),
      ...[d.weapon, d.armor].filter(Boolean).flatMap((iid) => w.items[iid].on_hurt || []),
    ];
    if (onHurt.length) {
      const notes = applyEffects(g, d, a, onHurt);
      if (notes) g.say(notes, "combat");
    }
  }
  return true;
}

const performs = (g, a) => unique(Object.values(a.enabled)).map((s) => g.world.skills[s]).filter((s) => s.perform);

/** Performs the player could use right now (ignoring neili and cooldown). */
export function usablePerforms(g) {
  const p = g.player, t = attackType(g.world, p);
  return performs(g, p).filter((s) => selfOnly(s.perform) || (g.fighting.length && p.enabled[t] === s.id));
}

function doPerform(g, a, d, skill) {
  const pf = skill.perform, w = g.world;
  a.neili -= pf.cost;
  a.cooldowns[skill.id] = pf.cooldown;
  g.say(fmt(g, pf.text, a, d || a), "combat");
  if (selfOnly(pf)) {
    const hp = a.hp, neili = a.neili;
    const heal = pf.heal ? pf.heal + eff(w, a, "force") * 2 : 0;
    a.hp = Math.min(a.max_hp, a.hp + heal + div(a.max_hp * pf.heal_pct, 100));
    a.neili = Math.min(a.max_neili, a.neili + div(a.max_neili * pf.neili_pct, 100));
    const gains = [a.hp > hp ? `气血 +${a.hp - hp}` : "", a.neili > neili ? `内力 +${a.neili - neili}` : ""];
    const harmful = Object.keys(a.effects).filter((e) => !w.effects[e].buff);
    if (pf.cleanse && (a.stun || harmful.length)) {
      a.stun = 0;
      a.effects = Object.fromEntries(Object.entries(a.effects).filter(([e]) => !harmful.includes(e)));
      gains.push(harmful.length ? "伤势尽去" : "神志一清");
    }
    if (gains.some(Boolean)) g.say(`${nameOf(g, a)}的气色好了许多。（${gains.filter(Boolean).join("，")}）`, "gain");
    performApplies(g, a, a, pf.apply);
    return;
  }
  let mult = pf.mult;
  const stacks = pf.scale_effect ? get(a.effects, pf.scale_effect, [0])[0] : 0;
  if (stacks) {
    mult = pf.mult + pf.scale_mult * stacks;
    const efName = w.effects[pf.scale_effect].name;
    if (pf.consume_effect) {
      g.say(`（${nameOf(g, a)}尽数引动「${efName}」×${stacks}，威势骤增！）`, "combat");
    } else {
      g.say(`（${nameOf(g, a)}借「${efName}」×${stacks}催动绝招，威势骤增！）`, "combat");
    }
  }
  let landed = false;
  for (let i = 0; i < pf.hits; i++) {
    if (strike(g, a, d, mult, skill, PERFORM_HIT_BONUS)) landed = true;
    if (d.hp <= 0) break;
  }
  if (stacks && pf.consume_effect && landed) delete a.effects[pf.scale_effect];
  if (d.hp <= 0) return;
  if (pf.stun) {
    d.stun = pf.stun;
    g.say(`${nameOf(g, d)}被打得晕头转向！`, "combat");
  }
  performApplies(g, a, d, pf.apply);
}

function performApplies(g, a, d, applies) {
  const notes = applyEffects(g, a, d, applies);
  if (notes) g.say(notes, "combat");
}

export function runRound(g) {
  const p = g.player;
  let enemies = g.fighting.map((i) => g.mobs[i]).filter((m) => m.alive && m.room === p.room);
  g.fighting = enemies.map((m) => m.iid);
  if (!enemies.length) return;
  for (const x of [p, ...enemies]) effectsRound(g, x);
  if (p.hp <= 0) {
    playerDown(g);
    return;
  }
  checkDead(g);
  enemies = enemies.filter((m) => m.alive);
  if (!enemies.length) return;
  const target = enemies[0];
  if (p.stun) {
    p.stun -= 1;
    g.say("你眼冒金星，一时回不过神来。", "combat");
  } else {
    strike(g, p, target);
  }
  fightGain(g, [attackType(g.world, p), "dodge", "parry", "force"], FIGHT_SHARE);
  checkDead(g);
  for (const m of enemies) {
    if (!m.alive) continue;
    if (m.stun) {
      m.stun -= 1;
      g.say(`${m.name}眼冒金星，一时回不过神来。`, "combat");
      continue;
    }
    const ready = performs(g, m).filter((s) => !get(m.cooldowns, s.id, 0) && m.neili >= s.perform.cost
      && (!selfOnly(s.perform) || m.hp < div(m.max_hp, 2)));
    if (ready.length && g.rng.random() < NPC_PERFORM_CHANCE) doPerform(g, m, p, g.rng.choice(ready));
    else strike(g, m, p);
    if (p.hp <= 0) {
      playerDown(g);
      return;
    }
  }
}

export function checkDead(g) {
  const p = g.player, w = g.world;
  let beaten = false;
  for (const iid of [...g.fighting]) {
    const m = g.mobs[iid], n = m.npc;
    if (m.hp > Math.max(0, Math.trunc(m.max_hp * n.flee_at))) continue;
    m.alive = false;
    m.respawn_in = n.respawn;
    beaten = true;
    g.fighting.splice(g.fighting.indexOf(iid), 1);
    g.setFlag(`kill:${n.id}`);
    if (n.last_words) g.say(fmt(g, n.last_words, m, p), "say");
    g.say(fmt(g, n.defeat || "$N晃了两晃，扑通一声倒在地上，再也起不来了。", m, p), "combat");
    p.exp += n.exp;
    p.pot += n.pot;
    refresh(w, p);  // more experience, more 精神
    g.say(`你获得了 ${n.exp} 点经验、${n.pot} 点潜能。`, "gain");
    if (n.money) {
      const silver = g.rng.randint(div(n.money, 2), n.money);
      p.money += silver;
      g.say(`你从${m.name}身上搜出 ${silver} 两银子。`, "gain");
    }
    const here = g.ground[m.room] ??= {};
    for (const [item, chance] of n.loot) {
      if (!g.check(get(n.loot_need, item, []))) continue;
      if (w.items[item].unique && g.uniqueTaken(item)) continue;
      if (g.rng.random() < chance) {
        here[item] = get(here, item, 0) + 1;
        const rare = chance < RARE ? "这可是难得一见的东西！" : "";
        g.say(`${m.name}身上掉出了${w.items[item].name}。${rare}`, "gain");
      }
    }
  }
  if (beaten && !g.fighting.length) g.runEvents("won");  // the last one here is down
}

function playerDown(g) {
  const p = g.player, w = g.world;
  g.fighting = [];
  clearEffects(p);
  const lost = div(p.exp, 20);
  p.exp -= lost;
  refresh(w, p);
  p.room = get(w.area_respawn, g.room.area, w.respawn);
  p.hp = Math.max(1, div(p.max_hp, 3));
  p.stun = 0;
  g.say("你只觉眼前一黑，什么都不知道了……", "warn");
  g.say(`不知过了多久，你悠悠醒转，发现自己躺在「${g.room.name}」里。（经验 -${lost}）`, "warn");
}

/** The fight with m begins: weak spots of m the player knows of tell from the start. */
export function engage(g, m) {
  g.fighting.push(m.iid);
  for (const wk of m.npc.weak) {
    if (g.check(wk.need)) {
      const notes = wk.apply.map((ap) => addEffect(g, g.player, m, ap)).join("");
      g.say(fmt(g, wk.text, g.player, m) + notes, "gain");
    }
  }
}

/** Aggressive mobs attack on sight; a story fight waits for the player's first blow. */
export function onEnter(g, mobs) {
  const before = [...g.fighting];
  const attackers = mobs.filter((m) => m.alive && m.npc.aggressive && !g.fighting.includes(m.iid));
  for (const m of [...attackers].sort((a, b) => a.max_hp - b.max_hp)) {  // the small fry first
    if (g.player.meditating) stopMeditation(g);
    if (g.training) stopTraining(g);
    g.say(fmt(g, m.npc.greet || "$N一言不发，向$n扑了过来！", m, g.player), "combat");
    engage(g, m);
  }
  g.fighting = [...before, ...attackers.map((m) => m.iid)];  // yet the leader is the one you face
  if (!before.length && attackers.length) {
    g.held = attackers.some((m) => m.npc.once);
    if (g.held) {
      const foe = maxBy(attackers, (m) => m.max_hp);
      g.say(`（${foe.name}摆开了架势，等着你出手。准备好了就「动手」；没准备好，现在「逃跑」一定走得掉。）`, "warn");
    }
  }
}

command(["kill", "attack", "k", "杀", "动手", "攻击"], (g, args) => {
  if (!args.length && g.fighting.length) args = [g.fighting[0]];  // 「动手」 alone: whoever is fighting you
  const m = g.needTarget(args, "攻击");
  if (!m) return;
  if (!m.npc.can_fight) {
    g.say(`你不能对${m.name}动手。`, "warn");
    return;
  }
  const toFront = () => {
    g.fighting.splice(g.fighting.indexOf(m.iid), 1);
    g.fighting.unshift(m.iid);
  };
  if (g.held) {  // a story fight starts with the player's first blow
    g.held = false;
    if (g.fighting.includes(m.iid)) {
      toFront();
      g.say(`你对着${m.name}大喝一声：「看招！」`, "combat");
      return;
    }
  }
  if (g.fighting.includes(m.iid)) {
    if (g.fighting[0] === m.iid) {
      g.say(`你已经在和${m.name}交手了。`, "warn");
    } else {  // in a fight with several: turn on this one
      toFront();
      g.say(`你转身攻向${m.name}！`, "combat");
    }
    return;
  }
  g.say(`你对着${m.name}大喝一声：「看招！」`, "combat");
  engage(g, m);
}, { help: "和某人动手" });

command(["perform", "pfm", "绝招"], (g, args) => {
  const p = g.player;
  const choices = usablePerforms(g);
  const token = args.join(" ");
  const skill = token
    ? choices.find((s) => [s.id, s.name, s.perform.name].includes(token)) ?? null
    : choices.find((s) => !get(p.cooldowns, s.id, 0) && p.neili >= s.perform.cost) ?? choices[0] ?? null;
  if (!skill) {
    g.say(!g.fighting.length ? "你现在没有可以施展的绝招。" : "你现在用不出这样的绝招。", "warn");
    return;
  }
  const pf = skill.perform;
  const cd = get(p.cooldowns, skill.id, 0);
  if (cd) {
    g.say(`「${pf.name}」还要再等 ${cd} 回合才能施展。`, "warn");
    return;
  }
  if (p.neili < pf.cost) {
    g.say(`你的内力不够，施展不出「${pf.name}」。（需要 ${pf.cost} 点）`, "warn");
    return;
  }
  const target = g.fighting.length ? g.mobs[g.fighting[0]] : null;
  if (target && !selfOnly(pf)) g.held = false;  // opening a story fight with a perform starts it
  doPerform(g, p, target, skill);
  if (target) fightGain(g, skill.types.filter((t) => p.enabled[t] === skill.id).slice(0, 1), PERFORM_SHARE);
  checkDead(g);
}, { help: "施展绝招，例如「绝招」或「绝招 武功名」" });

command(["flee", "逃跑", "逃"], (g) => {
  const p = g.player, w = g.world;
  if (!g.fighting.length) {
    g.say("你又没在打架，逃什么？", "warn");
    return;
  }
  const enemy = Math.max(...g.fighting.map((i) => eff(w, g.mobs[i], "dodge") * 2 + attr(w, g.mobs[i], "dex")));
  const mine = eff(w, p, "dodge") * 2 + attr(w, p, "dex");
  if (!g.held && g.rng.random() > Math.min(0.85, Math.max(0.15, 0.4 + (mine - enemy) / 100))) {
    g.say("你想要逃跑，却被缠住了，脱身不得！", "warn");
    return;
  }
  const exits = Object.entries(g.room.exits).filter(([d]) => g.open(d)).map(([, dest]) => dest);
  const dest = exits.includes(g.last_room) ? g.last_room : g.rng.choice(exits);
  g.fighting = [];
  g.held = false;
  g.last_room = p.room;
  p.room = dest;
  g.say(`你瞅准空子，转身就跑，一口气逃到了「${g.room.name}」。`, "warn");
  onEnter(g, g.mobsHere());
}, { help: "战斗中逃跑" });
