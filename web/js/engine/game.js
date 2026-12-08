// Game state and the general commands (moving, looking, items, talking, trading, saving).
// A port of wuxia/engine/game.py: game.do(line) and game.tick() return the messages to show.

import * as combat from "./combat.js";
import { COMMANDS, DIR_ALIASES, HELP, PASSIVE, command, isDigit, parse, splitCount, toInt } from "./commands.js";
import { ATTRS, DIRECTIONS, get, has, newActor, newPlayerState, partition, splitCmp } from "./model.js";
import { div } from "./py.js";
import * as skills from "./skills.js";
import { said, speech } from "./text.js";

export const SAVE_SLOTS = 5;
// skills.js and combat.js were evaluated first (modules run their imports first): the general
// commands below go to the front of the help list, as in the Python engine.
const helpStart = HELP.length;

const CMP = {
  ">=": (a, b) => a >= b, "<=": (a, b) => a <= b, "==": (a, b) => a === b,
  "!=": (a, b) => a !== b, ">": (a, b) => a > b, "<": (a, b) => a < b,
};

export const msg = (text, kind = "info") => ({ text, kind });  // kind: info/room/say/combat/gain/warn/dim

export const rollAttrs = (rng) => Object.fromEntries(Object.keys(ATTRS).map((a) => [a, rng.randint(12, 22)]));

function counter(ids) {
  const out = {};
  for (const id of ids) out[id] = get(out, id, 0) + 1;
  return out;
}

export function newPlayer(world, name, attrs) {
  const p = newPlayerState({
    name, attrs: { ...attrs }, hp: 1, max_hp: 1, room: world.start, money: world.start_money,
    pot: world.start_pot, inventory: counter(world.start_items), visited: [world.start],
  });
  skills.refresh(world, p);
  p.hp = p.max_hp;
  p.jing = p.max_jing;
  return p;
}

/** A player from saved JSON (this engine's or the terminal game's), unknown fields dropped. */
export function playerFromSave(data) {
  const p = newPlayerState({ name: "", attrs: {}, hp: 1, max_hp: 1, room: "" });
  for (const k of Object.keys(p)) if (has(data, k)) p[k] = structuredClone(data[k]);
  return p;
}

/** What a save holds: the player as JSON, with the fight-only state cleared (save.py). */
/** How long a save has been played, e.g. 已玩 2小时05分. */
export function playedLabel(seconds) {
  const mins = Math.floor((seconds || 0) / 60), h = Math.floor(mins / 60), m = mins % 60;
  return h ? `已玩 ${h}小时${String(m).padStart(2, "0")}分` : `已玩 ${m}分钟`;
}

export function savedPlayer(p) {
  return { ...structuredClone(p), meditating: false, effects: {}, revived: false, version: 1 };
}

function spawn(world, npcId, iid, room) {
  const n = world.npcs[npcId];
  return {
    ...newActor({
      name: n.name, attrs: { ...n.attrs }, hp: n.hp, max_hp: n.hp, neili: n.neili, max_neili: n.neili,
      skills: { ...n.skills }, enabled: { ...n.enabled }, weapon: n.weapon, armor: n.armor,
    }),
    iid, npc: n, room, alive: true, respawn_in: 0,
  };
}

const withCount = (name, n) => (n === 1 ? name : `${name}×${n}`);

export class Game {
  /** `store` keeps saves: { save(player, slot|null), load(slot) -> player JSON or null }. */
  constructor(world, player, rng, store = null) {
    this.world = world;
    this.rng = rng;
    this.store = store;
    this.out = [];
    this.reload(player);
  }

  /** Reset the world around `player` (used on startup and when loading a save slot). */
  reload(player) {
    const world = this.world;
    this.player = player;
    this.mobs = {};
    const seen = {};
    for (const room of Object.values(world.rooms)) {
      for (const nid of room.npcs) {
        seen[nid] = get(seen, nid, 0) + 1;
        const iid = `${nid}#${seen[nid]}`;
        const m = this.mobs[iid] = spawn(world, nid, iid, room.id);
        if (m.npc.chance < 1 && this.rng.random() >= m.npc.chance) {  // not around yet
          m.alive = false;
          m.respawn_in = m.npc.respawn;
        }
      }
    }
    for (const iid of Object.keys(player.inventory)) {  // saves from before unique items were tracked
      if (world.items[iid].unique && !player.obtained.includes(iid)) player.obtained.push(iid);
    }
    // a unique item already found is not put back
    this.ground = Object.fromEntries(Object.entries(world.rooms).map(([rid, r]) =>
      [rid, counter(r.items.filter((i) => !player.obtained.includes(i)))]));
    this.fighting = [];      // iids of mobs fighting the player
    this.held = false;       // a story fight waits for the player's first blow
    if (!player.visited.length) player.visited = Object.keys(this.reachable(player.room));
    this.last_room = player.room;  // where fleeing runs back to
    this.med_gain = 0;
    this.med_idle = false;   // this sitting began full at the cap: it lasts until the player acts
    this.training = null;    // ["learn"|"read"|"practice", skill_or_item_id]
    this.train_teacher = ""; // iid of the teacher when auto-learning
    this.progress = this.questProgress();
    this.choice = null;      // ["mob"|"prop", ref, replies] waiting for an answer
  }

  // ---------- entry points ----------

  /** Run one command line and return what the player sees. */
  do(line) {
    this.out = [];
    const [verb, args] = parse(line);
    if (verb === null) {
      this.say("什么？输入「帮助」查看可用的命令。", "warn");
    } else {
      if (this.player.meditating && !PASSIVE.has(verb)) skills.stopMeditation(this);
      if (this.training && !PASSIVE.has(verb)) skills.stopTraining(this);
      COMMANDS[verb](this, args);
    }
    this.visit();
    this.questNews();
    return this.flush();
  }

  /** Advance the world by one beat (one second in the UI). */
  tick() {
    this.out = [];
    const p = this.player;
    p.played += 1;
    if (this.fighting.length) {
      if (!this.held) combat.runRound(this);
    } else {
      combat.clearEffects(p);
      p.hp = Math.min(p.max_hp, p.hp + Math.max(1, div(p.max_hp, 25)));
      p.jing = Math.min(p.max_jing, p.jing + Math.max(1, div(p.max_jing, skills.JING_REGEN)));
    }
    if (p.meditating) skills.meditateTick(this);
    for (const actor of [p, ...Object.values(this.mobs)]) {
      actor.cooldowns = Object.fromEntries(Object.entries(actor.cooldowns).filter(([, v]) => v > 1).map(([k, v]) => [k, v - 1]));
    }
    const regen = skills.neiliRegen(this.world, p);
    if (regen) p.neili = Math.max(0, Math.min(p.max_neili, p.neili + regen));
    if (this.training && !this.fighting.length) skills.trainTick(this);
    for (const m of Object.values(this.mobs)) {
      if (!m.alive && !m.npc.once) {
        m.respawn_in -= 1;
        if (m.respawn_in <= 0) {
          if (m.npc.chance >= 1 || this.rng.random() < m.npc.chance) this.respawn(m);
          else m.respawn_in = m.npc.respawn;
        }
      } else if (!this.fighting.includes(m.iid)) {
        m.hp = m.max_hp;
        m.neili = m.max_neili;
        m.stun = 0;
        combat.clearEffects(m);
      }
    }
    this.visit();
    this.questNews();
    return this.flush();
  }

  // ---------- helpers ----------

  visit() {
    if (!this.player.visited.includes(this.player.room)) this.player.visited.push(this.player.room);
  }

  say(text, kind = "info") {
    this.out.push(msg(text, kind));
  }

  flush() {
    const out = this.out;
    this.out = [];
    return out;
  }

  get room() {
    return this.world.rooms[this.player.room];
  }

  mobsHere() {
    return Object.values(this.mobs).filter((m) => m.room === this.player.room && this.present(m));
  }

  open(direction, room = "") {
    const lock = get(this.world.rooms[room || this.player.room].locks, direction, null);
    return lock === null || this.check(lock.need) || Boolean(lock.open_after?.length && this.check(lock.open_after));
  }

  /** Exits the player can see here (or in `room`): hidden ones only once they are open. */
  exits(room = "") {
    const r = this.world.rooms[room || this.player.room];
    return Object.fromEntries(Object.entries(r.exits).filter(([d]) =>
      !(has(r.locks, d) && r.locks[d].hidden) || this.open(d, r.id)));
  }

  /** Rooms one can walk to from `start` through open exits (only through `within`, if given). */
  reachable(start, within = null) {
    const came = { [start]: null };
    const queue = [start];
    for (let i = 0; i < queue.length; i++) {
      const r = queue[i];
      for (const [d, nxt] of Object.entries(this.exits(r))) {
        if (!has(came, nxt) && this.open(d, r) && (within === null || within.has(nxt))) {
          came[nxt] = [r, d];
          queue.push(nxt);
        }
      }
    }
    return came;
  }

  /** Directions from here to `dest` through rooms already visited; null if there is no way. */
  path(dest) {
    const came = this.reachable(this.player.room, new Set(this.player.visited));
    if (!has(came, dest)) return null;
    const steps = [];
    while (came[dest]) {
      const [prev, d] = came[dest];
      steps.push(d);
      dest = prev;
    }
    return steps.reverse();
  }

  /** Chance encounters (奇遇) in the current room for this trigger. */
  runEvents(trigger) {
    const p = this.player;
    for (const e of Object.values(this.world.events)) {
      if (e.room !== p.room || e.on !== trigger || p.flags.includes(`event:${e.id}`)
        || !this.check(e.need) || this.rng.random() >= e.chance) continue;
      this.setFlag(`event:${e.id}`);
      this.say((e.title ? `【${e.title}】` : "") + e.text, e.title ? "gain" : "room");
      for (const iid of e.gives) {
        this.addItem(iid);
        this.say(`你得到了${this.world.items[iid].name}。`, "gain");
      }
      if (e.pot) {
        p.pot += e.pot;
        this.say(`你的潜能增加了 ${e.pot} 点。`, "gain");
      }
      for (const flag of e.sets) this.setFlag(flag);
      this.changeVars(e.changes);
    }
  }

  present(m) {
    const n = m.npc;
    return m.alive && this.check(n.need) && !(n.away.length && this.check(n.away))
      && !(n.once && this.player.flags.includes(`kill:${n.id}`));
  }

  propsHere() {
    return this.room.objects.filter((pr) => this.check(pr.need) && !(pr.away.length && this.check(pr.away)));
  }

  propAction(pr, verb) {
    return get(pr.actions, verb, []).find((v) => this.check(v.need)) ?? null;
  }

  propVerbs(pr) {
    return Object.keys(pr.actions).filter((v) => this.propAction(pr, v));
  }

  findProp(token) {
    const here = this.propsHere();
    return here.find((pr) => token === pr.id || token === pr.name)
      ?? here.find((pr) => token && pr.name.includes(token)) ?? null;
  }

  // ---------- story: conditions, flags, vars, quests ----------

  met(cond) {
    if (cond.startsWith("!")) return !this.met(cond.slice(1));
    const p = this.player;
    const [lhs, op, rhs] = splitCmp(cond);
    if (op) {
      const bound = parseInt(rhs, 10);
      const [kind, , arg] = partition(lhs, ":");
      let val;
      if (lhs === "money") val = p.money;
      else if (lhs === "exp") val = p.exp;
      else if (lhs === "pot") val = p.pot;
      else if (kind === "attr") val = skills.attr(this.world, p, arg);
      else if (kind === "skill") val = get(p.skills, arg, 0);
      else if (kind === "has") val = get(p.inventory, arg, 0);
      else if (kind === "var") val = get(p.vars, arg, 0);
      else return false;
      return CMP[op](val, bound);
    }
    const [kind, , arg] = partition(cond, ":");
    if (kind === "item") return p.obtained.includes(arg) || has(p.inventory, arg);
    if (kind === "has") return get(p.inventory, arg, 0) > 0;
    if (kind === "sect") return p.sect === arg;
    if (kind === "skill") return get(p.skills, arg, 0) > 0;
    return p.flags.includes(cond);
  }

  check(conds) {
    return conds.every((c) => this.met(c));
  }

  setFlag(flag) {
    if (!this.player.flags.includes(flag)) this.player.flags.push(flag);
  }

  changeVars(changes) {
    for (const [k, delta] of Object.entries(changes)) {
      if (!delta) continue;
      this.player.vars[k] = get(this.player.vars, k, 0) + delta;
      const label = get(this.world.vars, k, "");
      if (label) {
        this.say(`你的${label}${delta > 0 ? "增加" : "减少"}了 ${Math.abs(delta)} 点。（${this.player.vars[k]}）`,
          delta > 0 ? "gain" : "warn");
      }
    }
  }

  /** The answer m gives about `name` right now, or null. */
  topic(m, name) {
    return get(m.npc.ask, name, []).find((v) => this.check(v.need)) ?? null;
  }

  reward(exp = 0, pot = 0, money = 0) {
    const p = this.player;
    if (!(exp || pot || money)) return;
    p.exp += exp;
    p.pot += pot;
    p.money += money;
    skills.refresh(this.world, p);
    const gains = [exp ? `${exp} 点经验` : "", pot ? `${pot} 点潜能` : "", money ? `${money} 两银子` : ""];
    this.say("你获得了 " + gains.filter(Boolean).join("、") + "。", "gain");
  }

  finishTopic(t, giver, choiceKey) {
    const before = new Set(this.mobsHere().map((m) => m.iid));
    for (const flag of t.sets) this.setFlag(flag);
    this.changeVars(t.changes);
    for (const iid of t.gives) {
      if (!this.uniqueTaken(iid)) {
        this.addItem(iid);
        const name = this.world.items[iid].name;
        this.say(giver ? `${giver}把${name}交给了你。` : `你得到了${name}。`, "gain");
      }
    }
    for (const [sid, level] of Object.entries(t.grants)) skills.grant(this, this.world.skills[sid], level);
    if (t.note) this.say(t.note, "gain");
    this.choice = t.replies.length ? [...choiceKey, t.replies] : null;
    const opts = this.replies();
    if (opts.length) {
      this.say("你可以回答（输入「答 1」，或点菜单里的按钮）：　"
        + opts.map((r, i) => `${i + 1}.${r.label}`).join("　"), "room");
    }
    this.fighting = this.fighting.filter((iid) => this.present(this.mobs[iid]));
    if (!this.fighting.length) this.held = false;
    const appeared = this.mobsHere().filter((m) => !before.has(m.iid));
    if (appeared.length) combat.onEnter(this, appeared);
  }

  /** m says answer t; whatever it hands over, takes or sets happens. */
  answer(m, t) {
    if (t.cost > 0 && this.player.money >= t.cost) {
      this.player.money -= t.cost;
      this.say(`你付给${m.name} ${t.cost} 两银子。`, "dim");
    }
    for (const iid of t.takes) {
      if (get(this.player.inventory, iid, 0)) {
        this.removeItem(iid);
        this.say(`你把${this.world.items[iid].name}交给了${m.name}。`, "dim");
      }
    }
    this.say(said(m.name, m.npc.verb, t.text), "say");
    this.finishTopic(t, m.name, ["mob", m.iid]);
    if (t.fight) COMMANDS.kill(this, [m.iid]);
  }

  /** Act on room object pr with outcome t. */
  interact(pr, t) {
    if (t.cost > 0 && this.player.money >= t.cost) {
      this.player.money -= t.cost;
      this.say(`你花去了 ${t.cost} 两银子。`, "dim");
    }
    for (const iid of t.takes) {
      if (get(this.player.inventory, iid, 0)) {
        this.removeItem(iid);
        this.say(`你用上了${this.world.items[iid].name}。`, "dim");
      }
    }
    this.say(t.text, "room");
    this.finishTopic(t, "", ["prop", `${this.player.room}:${pr.id}`]);
  }

  /** What the player can choose/say back to whoever or whatever is waiting here. */
  replies() {
    if (!this.choice) return [];
    const [kind, ref, opts] = this.choice;
    if (kind === "mob") {
      const m = get(this.mobs, ref, null);
      if (!m || m.room !== this.player.room || !this.present(m)) return [];
    } else {
      const [roomId, , propId] = partition(ref, ":");
      if (roomId !== this.player.room || !this.propsHere().some((pr) => pr.id === propId)) return [];
    }
    return opts.filter((r) => this.check(r.need));
  }

  topics(m) {
    return Object.keys(m.npc.ask).filter((t) => this.topic(m, t));
  }

  /** Quest id -> number of steps done, for the quests that have started. */
  questProgress() {
    const out = {};
    for (const q of this.world.quests) {
      if (this.check(q.start)) {
        const done = q.steps.map((s, i) => (this.check(s.done) ? i : -1)).filter((i) => i >= 0);
        out[q.id] = done.length ? Math.max(...done) + 1 : 0;
      }
    }
    return out;
  }

  questNews() {
    const now = this.questProgress();
    for (const q of this.world.quests) {
      if (!has(now, q.id) || now[q.id] === get(this.progress, q.id, -1)) continue;
      const n = now[q.id];
      if (!has(this.progress, q.id)) this.say(`【记事】新的事情：「${q.title}」`, "gain");
      if (n === q.steps.length) {
        this.say(`【记事】「${q.title}」完成。` + q.end, "gain");
        this.reward(q.exp, q.pot, q.money);
      } else {
        this.say(`【记事】${this.stepText(q.steps[n])}`, "gain");
      }
    }
    this.progress = now;
  }

  stepText(s) {
    return s.variants.find((v) => this.check(v.need))?.text ?? s.text;
  }

  groundHere() {
    return this.ground[this.player.room] ??= {};
  }

  findMob(token) {
    const here = this.mobsHere();
    return here.find((m) => [m.iid, m.npc.id, m.name].includes(token) || (m.npc.title && token === m.npc.title))
      ?? here.find((m) => token && (m.name.includes(token) || m.npc.title.includes(token))) ?? null;
  }

  findItem(counts, token) {
    const items = Object.entries(counts).filter(([, n]) => n > 0).map(([i]) => this.world.items[i]);
    return items.find((it) => token === it.id || token === it.name)
      ?? items.find((it) => token && it.name.includes(token)) ?? null;
  }

  findSkill(token) {
    return Object.values(this.world.skills).find((s) => token === s.id || token === s.name) ?? null;
  }

  addItem(itemId, n = 1) {
    const p = this.player;
    p.inventory[itemId] = get(p.inventory, itemId, 0) + n;
    if (this.world.items[itemId].unique && !p.obtained.includes(itemId)) p.obtained.push(itemId);
  }

  /** A unique item already exists: the player has (had) it, or it lies on some ground. */
  uniqueTaken(itemId) {
    return this.player.obtained.includes(itemId) || Object.values(this.ground).some((c) => has(c, itemId));
  }

  removeItem(itemId, n = 1) {
    const p = this.player;
    p.inventory[itemId] -= n;
    if (p.inventory[itemId] <= 0) {
      delete p.inventory[itemId];
      if (p.weapon === itemId) p.weapon = "";
      if (p.armor === itemId) p.armor = "";
    }
  }

  needTarget(args, verb) {
    if (!args.length) {
      this.say(`你要${verb}谁？`, "warn");
      return null;
    }
    const m = this.findMob(args.join(" "));
    if (!m) this.say("这里没有这个人。", "warn");
    return m;
  }

  condition(a) {
    const r = a.hp / Math.max(1, a.max_hp);
    if (r > 0.9) return "看起来气血充盈，并没有受伤。";
    if (r > 0.6) return "似乎受了点轻伤，不过并不碍事。";
    if (r > 0.3) return "受伤不轻，脚步有些踉跄。";
    return "已经奄奄一息，命在旦夕了！";
  }

  describeMob(m) {
    const n = m.npc;
    const title = n.title ? `${n.title}「${m.name}」` : m.name;
    const look = n.looks.find((t) => this.check(t.need))?.text;  // e.g. hurt, not in a fight
    const lines = [title, n.desc, look || m.name + this.condition(m)];
    if (n.can_fight) lines.push(combat.compare(this, m));
    return lines.filter(Boolean).join("\n");
  }

  describeItem(it) {
    const w = this.world;
    const lines = [it.name, it.desc];
    const extra = itemTraitsBrief(it.traits);
    if (it.kind === "weapon") lines.push(`兵器 · ${get(w.skill_types, it.skill_type, "")} · 伤害 +${it.damage}` + (extra ? ` · ${extra}` : ""));
    else if (it.kind === "armor") lines.push(`护具 · 防御 +${it.defense}` + (extra ? ` · ${extra}` : ""));
    if ((it.kind === "weapon" || it.kind === "armor") && ((it.on_hit || []).length || (it.on_hurt || []).length)) {
      const gearFx = [gearApplyBrief(w, it.on_hit || [], "命中时"), gearApplyBrief(w, it.on_hurt || [], "受击时")].filter(Boolean).join("；");
      lines.push(`特效 · ${gearFx}`);
    }
    else if (it.kind === "drug") {
      const effects = [it.hp ? `气血 +${it.hp}` : "", it.neili ? `内力 +${it.neili}` : "",
        ...it.cures.map((e) => `可除${w.effects[e].name}`),
        ...Object.entries(it.attrs).map(([a, n]) => `${ATTRS[a]}永久 +${n}`),
        ...Object.entries(it.traits || {}).map(([k, v]) => `永久${TRAIT_FMT[k](v)}`),
        ...(it.apply || []).map((ap) => drugApplyBrief(w, ap))];
      lines.push("药品 · " + effects.filter(Boolean).join("，"));
    } else if (it.kind === "book") {
      lines.push(`秘籍 · 可研读「${w.skills[it.skill].name}」至 ${it.cap} 级`);
    }
    if (it.money) lines.push(`打开来，里面有 ${it.money} 两银子`);
    if (it.unique) lines.push("要紧之物，世间仅此一件，不能丢弃或出售");
    else if (it.value) lines.push(`价值 ${it.value} 两银子`);
    return lines.filter(Boolean).join("\n");
  }

  describeProp(pr) {
    const verbs = this.propVerbs(pr);
    const lines = [pr.name, pr.desc];
    if (verbs.length) lines.push("可以：" + verbs.join("、"));
    return lines.filter(Boolean).join("\n");
  }

  respawn(m) {
    const fresh = spawn(this.world, m.npc.id, m.iid, m.room);
    this.mobs[m.iid] = fresh;
    if (fresh.room === this.player.room && this.present(fresh)) {
      this.say(fresh.npc.arrive ? combat.fmt(this, fresh.npc.arrive, fresh, this.player) : `${fresh.name}走了过来。`, "dim");
      combat.onEnter(this, [fresh]);
    }
  }
}

// ---------- moving and looking ----------

function go(g, args) {
  const d = args.length ? get(DIR_ALIASES, args[0].toLowerCase(), null) : null;
  if (g.fighting.length) {
    g.say("你正在战斗中，脱不开身！想走就先「逃跑」。", "warn");
    return;
  }
  if (d === null || !has(g.exits(), d)) {
    g.say("这个方向没有路。", "warn");
    return;
  }
  if (!g.open(d)) {
    g.say(g.room.locks[d].text, "warn");
    return;
  }
  step(g, d, `你往${DIRECTIONS[d]}走去，来到了「${g.world.rooms[g.room.exits[d]].name}」。`);
}
command(["go", "走"], go, { help: "朝某个方向走，例如「北」「n」「go north」" });

/** Walk through an open exit, say `text`, then meet whoever and whatever is there. */
function step(g, d, text = "") {
  g.last_room = g.player.room;
  g.player.room = g.room.exits[d];
  g.visit();
  if (text) g.say(text, "room");
  combat.onEnter(g, g.mobsHere());
  g.runEvents("enter");
}

command(["goto", "去往", "前往", "去"], (g, args) => {
  const w = g.world, p = g.player;
  const name = args.join(" ");
  if (has(DIR_ALIASES, name.toLowerCase())) {  // 「去 北」
    go(g, args);
    return;
  }
  if (g.fighting.length) {
    g.say("你正在战斗中，脱不开身！想走就先「逃跑」。", "warn");
    return;
  }
  let matches = p.visited.filter((r) => name === r);
  if (!matches.length) matches = p.visited.filter((r) => name === w.rooms[r].name);
  if (!matches.length && name) matches = p.visited.filter((r) => w.rooms[r].name.includes(name));
  const dest = matches.find((r) => r !== p.room) ?? matches[0] ?? null;
  if (dest === null) {
    g.say(name ? "你没去过这个地方。" : "你要去哪里？", "warn");
    return;
  }
  if (dest === p.room) {
    g.say(`你就在「${w.rooms[dest].name}」。`, "warn");
    return;
  }
  const steps = g.path(dest);
  if (steps === null) {
    g.say(`眼下没有路能走到「${w.rooms[dest].name}」。`, "warn");
    return;
  }
  let passed = [];
  for (const d of steps) {
    const mark = g.out.length;
    step(g, d);
    passed.push(g.room.name);
    if (g.out.length > mark || p.room === dest) {  // something happened here, or arrived
      const there = passed.pop();
      g.out.splice(mark, 0, msg((passed.length ? `你经过${passed.join("、")}，` : "你") + `来到了「${there}」。`, "room"));
      passed = [];
    }
    if (g.fighting.length) break;  // set upon on the way
  }
}, { help: "走到去过的地方，例如「去往 客栈」；路上遇到动手的就停下" });

function look(g, args) {
  if (!args.length) {
    const r = g.room;
    g.say(`【${r.name}】${r.area && " · " + r.area}`, "room");
    g.say(r.desc);
    const exits = Object.entries(g.exits()).map(([d, dest]) =>
      `${DIRECTIONS[d]}（${g.world.rooms[dest].name}${!g.open(d) ? "，不通" : ""}）`).join("、");
    g.say(`出口：${exits || "无"}`, "dim");
    const people = g.mobsHere();
    if (people.length) g.say("这里有：" + people.map((m) => m.name).join("、"), "dim");
    const props = g.propsHere();
    if (props.length) g.say("景物：" + props.map((pr) => pr.name).join("、"), "dim");
    const things = g.groundHere();
    if (Object.keys(things).length) {
      g.say("地上有：" + Object.entries(things).map(([i, n]) => withCount(g.world.items[i].name, n)).join("、"), "dim");
    }
    return;
  }
  const token = args.join(" ");
  const m = g.findMob(token);
  const shopGoods = () => Object.fromEntries(sellersHere(g).flatMap((v) => v.npc.sells.map((i) => [i, 1])));
  const it = m ? null : g.findItem(g.player.inventory, token) || g.findItem(g.groundHere(), token) || g.findItem(shopGoods(), token);
  const pr = m || it ? null : g.findProp(token);
  if (m) g.say(g.describeMob(m));
  else if (it) g.say(g.describeItem(it));
  else if (pr) g.say(g.describeProp(pr));
  else g.say("你要看什么？", "warn");
}
command(["look", "l", "看", "观察", "查看"], look, { help: "观察四周，或「看 某人/某物」", passive: true });

command(["score", "hp", "状态"], (g) => {
  const p = g.player, w = g.world;
  const sect = get(w.sects, p.sect, "无门无派");
  g.say(`${p.name}  ${sect}` + (p.master ? `  师父：${w.npcs[p.master].name}` : ""), "room");
  const bonus = skills.attrBonus(w, p);
  g.say(Object.entries(ATTRS).map(([a, label]) => `${label} ${p.attrs[a] + bonus[a]}`
    + (bonus[a] ? `（先天 ${p.attrs[a]}，武功 +${bonus[a]}）` : "")).join("  "));
  g.say(`气血 ${p.hp}/${p.max_hp}  内力 ${p.neili}/${p.max_neili}  精神 ${p.jing}/${p.max_jing}`);
  g.say(`经验 ${p.exp}  潜能 ${p.pot}  银两 ${p.money}`);
  if (Object.keys(p.traits || {}).length) g.say(`天赋  ${itemTraitsBrief(p.traits)}`);
  if (Object.keys(w.vars).length) g.say(Object.entries(w.vars).map(([k, label]) => `${label} ${get(p.vars, k, 0)}`).join("  "));
}, { help: "查看自己的状态", passive: true });

command(["help", "帮助", "?"], (g) => {
  g.say("可用的命令（也可以直接用鼠标点击房间里的出口、人物和物品）：", "room");
  for (const [names, text] of HELP) g.say(`  ${names} — ${text}`, "dim");
}, { help: "显示这份命令列表", passive: true });

function parseSlot(args) {
  if (!args.length) return null;
  return isDigit(args[0]) && toInt(args[0]) >= 1 && toInt(args[0]) <= SAVE_SLOTS ? toInt(args[0]) : 0;
}

command(["save", "存档"], (g, args) => {
  if (!g.store) {
    g.say("没有设置存档位置。", "warn");
    return;
  }
  const slot = parseSlot(args);
  if (slot === 0) {
    g.say(`存档位请填 1 到 ${SAVE_SLOTS}。`, "warn");
    return;
  }
  g.store.save(g.player, slot);
  g.say(slot === null ? "进度已保存。" : `进度已存入存档位 ${slot}（${g.room.name}）。`, "gain");
}, { help: `保存进度，或指定存档位（如「存档 1」～「存档 ${SAVE_SLOTS}」）`, passive: true });

command(["load", "读档"], (g, args) => {
  if (!g.store) {
    g.say("没有设置存档位置。", "warn");
    return;
  }
  const slot = parseSlot(args);
  if (!slot) {
    g.say(`要读取哪个存档位？例如：读档 1（1～${SAVE_SLOTS}）`, "warn");
    return;
  }
  const data = g.store.load(slot);
  if (!data) {
    g.say(`存档位 ${slot} 还是空的。`, "warn");
    return;
  }
  const player = playerFromSave(data);
  skills.refresh(g.world, player);
  g.reload(player);
  g.store.save(g.player, null);
  g.say(`已读取存档位 ${slot}，回到「${g.room.name}」。`, "gain");
  look(g, []);
}, { help: `读取手动存档位（如「读档 1」～「读档 ${SAVE_SLOTS}」）` });

// ---------- items ----------

command(["inventory", "i", "背包"], (g) => {
  const p = g.player;
  g.say(`你身上带着 ${p.money} 两银子，以及：`, "room");
  if (!Object.keys(p.inventory).length) g.say("  什么都没有。", "dim");
  for (const [iid, n] of Object.entries(p.inventory)) {
    const mark = iid === p.weapon || iid === p.armor ? "（已装备）" : "";
    g.say(`  ${withCount(g.world.items[iid].name, n)}${mark}`);
  }
}, { help: "查看随身物品", passive: true });

command(["get", "take", "拿", "捡", "拾取"], (g, args) => {
  const here = g.groundHere();
  let targets = [];
  if (args.length === 1 && args[0] === "all") targets = Object.keys(here).map((i) => g.world.items[i]);
  else if (args.length) {
    const it = g.findItem(here, args.join(" "));
    if (it) targets = [it];
  }
  if (!targets.length) {
    g.say("地上没有这样东西。", "warn");
    return;
  }
  for (const it of targets) {
    const n = here[it.id];
    delete here[it.id];
    g.addItem(it.id, n);
    g.say(`你捡起了${withCount(it.name, n)}。`);
  }
}, { help: "捡起地上的东西，「捡 all」全部捡起" });

command(["drop", "丢", "丢弃"], (g, args) => {
  const it = args.length ? g.findItem(g.player.inventory, args.join(" ")) : null;
  if (!it) {
    g.say("你身上没有这样东西。", "warn");
    return;
  }
  if (it.unique) {
    g.say(`${it.name}是要紧的东西，可不能随手丢掉。`, "warn");
    return;
  }
  g.removeItem(it.id);
  const here = g.groundHere();
  here[it.id] = get(here, it.id, 0) + 1;
  g.say(`你丢下了${it.name}。`);
}, { help: "丢下身上的东西" });

command(["wield", "equip", "wear", "装备", "穿"], (g, args) => {
  const p = g.player;
  const gear = Object.fromEntries(Object.entries(p.inventory).filter(([i]) => ["weapon", "armor"].includes(g.world.items[i].kind)));
  const it = args.length ? g.findItem(gear, args.join(" ")) : null;
  if (!it) {
    g.say("你身上没有可以装备的这样东西。", "warn");
    return;
  }
  if (it.kind === "weapon") {
    p.weapon = it.id;
    g.say(it.skill_type === "unarmed" ? `你戴上了${it.name}。` : `你把${it.name}握在手中。`);
  } else {
    p.armor = it.id;
    g.say(`你穿上了${it.name}。`);
  }
}, { help: "装备兵器或护具" });

command(["unwield", "unequip", "卸下", "脱"], (g, args) => {
  const p = g.player;
  const worn = Object.fromEntries(Object.entries(p.inventory).filter(([i]) => i === p.weapon || i === p.armor));
  const it = args.length ? g.findItem(worn, args.join(" ")) : null;
  if (!it) {
    g.say("你并没有装备这样东西。", "warn");
    return;
  }
  if (p.weapon === it.id) p.weapon = "";
  else p.armor = "";
  g.say(`你卸下了${it.name}。`);
}, { help: "卸下兵器或护具" });

command(["eat", "use", "服用", "吃", "喝", "用"], (g, args) => {
  const p = g.player;
  const drugs = Object.fromEntries(Object.entries(p.inventory).filter(([i]) => g.world.items[i].kind === "drug"));
  const it = args.length ? g.findItem(drugs, args.join(" ")) : null;
  if (!it) {
    g.say("你身上没有能吃的这样东西。", "warn");
    return;
  }
  const applies = it.apply || [];
  const traits = it.traits || {};
  if (applies.length && !g.fighting.length && !(it.hp || it.neili || it.cures.length || Object.keys(it.attrs).length || Object.keys(traits).length)) {
    g.say(`${it.name}须在交手时服用。`, "warn");
    return;
  }
  g.removeItem(it.id);
  const hp = Math.min(it.hp, p.max_hp - p.hp), neili = Math.min(it.neili, Math.max(0, p.max_neili - p.neili));
  p.hp += hp;
  p.neili += neili;
  const cured = it.cures.filter((e) => {
    const had = has(p.effects, e);
    delete p.effects[e];
    return had;
  }).map((e) => g.world.effects[e].name);
  for (const [a, n] of Object.entries(it.attrs)) p.attrs[a] += n;
  p.traits ||= {};
  for (const [k, v] of Object.entries(traits)) p.traits[k] = Math.round((get(p.traits, k, 0) + v) * 10000) / 10000;
  if (Object.keys(it.attrs).length || Object.keys(traits).length) {
    skills.refresh(g.world, p);
    g.say("你只觉一股热流直冲四肢百骸，浑身骨节噼啪作响，脱胎换骨一般。", "gain");
  }
  const applied = [];
  for (const ap of applies) {
    if (combat.addEffect(g, p, p, ap)) applied.push(`获得「${g.world.effects[ap.effect].name}」`);
  }
  const gains = [hp ? `气血 +${hp}` : "", neili ? `内力 +${neili}` : "", cured.length ? `${cured.join("、")}已除` : "",
    ...Object.entries(it.attrs).map(([a, n]) => `${ATTRS[a]} +${n}`),
    ...Object.entries(traits).map(([k, v]) => `永久${TRAIT_FMT[k](v)}`),
    ...applied];
  g.say(`你服下${it.name}，` + (gains.filter(Boolean).join("，") || "可惜没什么效果") + "。", "gain");
}, { help: "服用药品或食物" });

command(["open", "打开", "拆开"], (g, args) => {
  const p = g.player;
  let n;
  [n, args] = splitCount(args, 9999);
  const pouches = Object.fromEntries(Object.entries(p.inventory).filter(([i]) => g.world.items[i].money));
  const it = args.length ? g.findItem(pouches, args.join(" ")) : null;
  if (!it) {
    g.say("你身上没有能打开的这样东西。", "warn");
    return;
  }
  n = Math.min(n, p.inventory[it.id]);
  g.removeItem(it.id, n);
  p.money += it.money * n;
  g.say(`你解开${it.name}${n > 1 ? ` ×${n}` : ""}，倒出 ${it.money * n} 两银子。`, "gain");
}, { help: "打开钱袋之类的东西，例如「打开 钱袋」" });

const pct = (v) => `${Math.round(v * 100)}%`;
const signed = (v, text) => (v >= 0 ? "+" : "") + text;
const TRAIT_FMT = {
  hp_bonus: (v) => `气血上限 ${signed(v, `${v}`)}%`,
  neili_bonus: (v) => `内力上限 ${signed(v, `${v}`)}%`,
  neili_regen: (v) => `每回合内力 ${signed(v, `${v}`)}`,
  power: (v) => `招式伤害 ${signed(v, pct(v))}`,
  crit: (v) => `出招有 ${pct(v)} 的机会正中要害，伤害加五成`,
  hit: (v) => `命中几率 ${signed(v, pct(v))}`,
  evade: (v) => `闪避几率 ${signed(v, pct(v))}`,
  guard: (v) => `所受伤害 ${signed(-v, pct(-v))}`,
  absorb: (v) => `所受伤害的 ${pct(v)} 由内力抵挡`,
  revive: (v) => `每场战斗一次，气血将尽时回复 ${pct(v)} 气血`,
};
const itemTraitsBrief = (traits) => Object.entries(traits || {}).map(([k, v]) => TRAIT_FMT[k](v)).join("、");
const gearApplyBrief = (w, applies, when) => applies.map((ap) =>
  `${when}${ap.chance < 1 ? ` ${Math.round(ap.chance * 100)}% 几率` : ""}令${ap.on_self ? "自身" : "对手"}「${w.effects[ap.effect].name}」+${ap.stacks} 层`).join("；");
const drugApplyBrief = (w, ap) => {
  const ef = w.effects[ap.effect];
  const t = itemTraitsBrief(ef.traits);
  const name = ap.stacks > 1 ? `${ef.name}×${ap.stacks}` : ef.name;
  return t ? `${name}（${t}，${ef.rounds}回合）` : name;
};

export function itemBrief(w, it) {
  const extra = itemTraitsBrief(it.traits);
  if (it.kind === "weapon") return `${get(w.skill_types, it.skill_type, "")} · 伤害 +${it.damage}` + (extra ? ` · ${extra}` : "");
  if (it.kind === "armor") return `护具 · 防御 +${it.defense}` + (extra ? ` · ${extra}` : "");
  if (it.kind === "drug") {
    return [it.hp ? `气血 +${it.hp}` : "", it.neili ? `内力 +${it.neili}` : "",
      ...it.cures.map((e) => `解${w.effects[e].name}`),
      ...Object.entries(it.attrs).map(([a, n]) => `${ATTRS[a]}永久 +${n}`),
      ...Object.entries(it.traits || {}).map(([k, v]) => `永久${TRAIT_FMT[k](v)}`),
      ...(it.apply || []).map((ap) => drugApplyBrief(w, ap))].filter(Boolean).join("、");
  }
  if (it.kind === "book") {
    const sk = w.skills[it.skill];
    return `秘籍（${w.grades[sk.grade].name}）· 「${sk.name}」至 ${it.cap} 级`;
  }
  if (it.money) return `内含 ${it.money} 两银子`;
  return "";
}

// ---------- trading ----------

const sellersHere = (g) => g.mobsHere().filter((m) => m.npc.sells.length);

export function stockLeft(p, npc, iid) {
  if (!npc.stock || !has(npc.stock, iid)) return null;
  return Math.max(0, npc.stock[iid] - get(p.bought || {}, `${npc.id}:${iid}`, 0));
}

function matchVendor(sellers, token) {
  return sellers.find((m) => [m.iid, m.npc.id, m.name].includes(token) || (m.npc.title && token === m.npc.title))
    ?? sellers.find((m) => token && (m.name.includes(token) || m.npc.title.includes(token))) ?? null;
}

command(["list", "货物", "买什么"], (g, args) => {
  let sellers = sellersHere(g);
  if (!sellers.length) {
    g.say("这里没有人做买卖。", "warn");
    return;
  }
  if (args.length) {
    const v = matchVendor(sellers, args.join(" "));
    if (!v) {
      g.say("这里没有这个人做买卖。", "warn");
      return;
    }
    sellers = [v];
  }
  for (const v of sellers) {
    g.say(`${v.name}的货物：`, "room");
    for (const iid of v.npc.sells) {
      const it = g.world.items[iid];
      const brief = itemBrief(g.world, it);
      const left = stockLeft(g.player, v.npc, iid);
      const tag = left === null ? "" : (left === 0 ? "  [已售罄]" : `  [余 ${left}]`);
      g.say(`  ${it.name}  ${it.value} 两${tag}` + (brief ? `  （${brief}）` : ""));
    }
  }
}, { help: "看看店里卖什么", passive: true });

command(["buy", "买"], (g, args) => {
  const sellers = sellersHere(g);
  if (!sellers.length) {
    g.say("这里没有人做买卖。", "warn");
    return;
  }
  let n;
  [n, args] = splitCount(args);
  let v = null;
  if (args.length >= 2) {
    const picked = matchVendor(sellers, args[0]);
    if (picked) {
      v = picked;
      args = args.slice(1);
    }
  }
  const query = args.join(" ");
  let it = null;
  if (v) {
    it = query ? g.findItem(Object.fromEntries(v.npc.sells.map((i) => [i, 1])), query) : null;
  } else {
    v = sellers[0];
    if (query) {
      for (const cand of sellers) {
        const found = g.findItem(Object.fromEntries(cand.npc.sells.map((i) => [i, 1])), query);
        if (found) {
          v = cand;
          it = found;
          break;
        }
      }
    }
  }
  if (!it) {
    g.say(`${v.name}说道：「小店没有这样东西。」`, "say");
    return;
  }
  if (it.kind === "book" && (n > 1 || has(g.player.inventory, it.id))) {
    g.say(`${v.name}说道：「${it.name}本店只此一册。」`, "say");
    return;
  }
  const left = stockLeft(g.player, v.npc, it.id);
  if (left !== null) {
    if (left <= 0) {
      g.say(`${v.name}说道：「${it.name}已经卖光了。」`, "say");
      return;
    }
    if (n > left) {
      g.say(`${v.name}说道：「${it.name}眼下只剩 ${left} 件了。」`, "say");
      return;
    }
  }
  const cost = it.value * n;
  if (g.player.money < cost) {
    g.say(`${v.name}说道：「客官，您的银子不够啊。」`, "say");
    return;
  }
  g.player.money -= cost;
  if (left !== null) {
    const key = `${v.npc.id}:${it.id}`;
    g.player.bought ||= {};
    g.player.bought[key] = get(g.player.bought, key, 0) + n;
  }
  g.addItem(it.id, n);
  g.say(`你花 ${cost} 两银子买下了${withCount(it.name, n)}。`);
}, { help: "买东西，例如「买 金创药 3」" });

command(["sell", "卖"], (g, args) => {
  const sellers = sellersHere(g);
  if (!sellers.length) {
    g.say("这里没有人做买卖。", "warn");
    return;
  }
  let n;
  [n, args] = splitCount(args);
  let v = sellers[0];
  if (args.length >= 2) {
    const picked = matchVendor(sellers, args[0]);
    if (picked) {
      v = picked;
      args = args.slice(1);
    }
  }
  const it = args.length ? g.findItem(g.player.inventory, args.join(" ")) : null;
  if (!it) {
    g.say("你身上没有这样东西。", "warn");
    return;
  }
  if (it.unique || !it.value) {
    g.say(`${v.name}摆摆手：「这东西小店可不敢收。」`, "say");
    return;
  }
  n = Math.min(n, g.player.inventory[it.id]);
  const price = Math.max(1, div(it.value, 2)) * n;
  g.removeItem(it.id, n);
  g.player.money += price;
  g.say(`你把${withCount(it.name, n)}卖了 ${price} 两银子。`);
}, { help: "把东西卖给店家" });

// ---------- talking ----------

command(["talk", "交谈", "聊"], (g, args) => {
  const m = g.needTarget(args, "和谁聊");
  if (!m) return;
  const lines = m.npc.talk.filter((t) => g.check(t.need));
  if (!lines.length) {
    g.say(`${m.name}没有理你。`, "dim");
    return;
  }
  const line = g.rng.choice(lines);
  g.say(said(m.name, m.npc.verb, line.text), "say");
  for (const flag of line.sets) g.setFlag(flag);
  g.changeVars(line.changes);
}, { help: "和某人聊聊" });

command(["inspect", "examine", "调查", "查", "互动"], (g, args) => {
  if (!args.length) {
    const props = g.propsHere();
    if (!props.length) g.say("这里没什么可调查的。", "warn");
    else g.say("这里可以调查：" + props.map((pr) => pr.name).join("、"), "dim");
    return;
  }
  const pr = g.findProp(args[0]);
  if (!pr) {
    g.say("这里没有这样东西。", "warn");
    return;
  }
  const verbs = g.propVerbs(pr);
  if (args.length === 1) {
    if (verbs.length === 1) {
      g.choice = null;
      g.interact(pr, g.propAction(pr, verbs[0]));
    } else {
      g.say(g.describeProp(pr));
    }
    return;
  }
  const token = args.slice(1).join(" ");
  const verb = verbs.find((v) => token === v) ?? verbs.find((v) => token && v.includes(token)) ?? null;
  if (verb === null) {
    g.say(`你没法对${pr.name}做这件事。`, "warn");
    return;
  }
  g.choice = null;
  g.interact(pr, g.propAction(pr, verb));
}, { help: "查看或操作房间里的景物，例如「调查 铁匣」或「调查 铁匣 打开」" });

command(["ask", "问", "询问"], (g, args) => {
  if (args.length >= 3 && args[1] === "about") args = [args[0], ...args.slice(2)];
  if (args.length < 2) {
    g.say("你要问谁什么事？例如：问 掌柜 江湖", "warn");
    return;
  }
  const m = g.findMob(args[0]);
  if (!m) {
    g.say("这里没有这个人。", "warn");
    return;
  }
  const topic = args.slice(1).join(" ");
  const answer = g.topic(m, topic);
  g.choice = null;
  g.say(`你向${m.name}打听「${topic}」的消息。`, "dim");
  if (!answer) {
    g.say(`${m.name}摇摇头：「这个我可不清楚。」`, "say");
    return;
  }
  g.setFlag(`ask:${m.npc.id}:${topic}`);
  g.answer(m, answer);
}, { help: "向某人打听，例如「问 掌柜 江湖」" });

command(["reply", "答", "回答"], (g, args) => {
  const opts = g.replies();
  if (!opts.length) {
    g.say("没有人在等你回答。", "warn");
    return;
  }
  const token = args.join(" ");
  const pick = isDigit(token) && toInt(token) >= 1 && toInt(token) <= opts.length
    ? opts[toInt(token) - 1] : opts.find((r) => token && r.label.includes(token)) ?? null;
  if (!pick) {
    g.say("你要怎么回答？" + opts.map((r, i) => `${i + 1}.${r.label}`).join("　"), "warn");
    return;
  }
  const [kind, ref] = g.choice;
  if (kind === "mob") {
    g.say(`你说道：${speech(pick.label)}`, "dim");
    g.answer(g.mobs[ref], pick);
  } else {
    const propId = partition(ref, ":")[2];
    const pr = g.propsHere().find((x) => x.id === propId);
    g.say(`你选择了「${pick.label}」。`, "dim");
    g.interact(pr, pick);
  }
}, { help: "回答别人的问话，例如「答 1」" });

command(["quests", "quest", "记事", "任务"], (g) => {
  const lines = questLog(g);
  g.say("江湖记事：", "room");
  for (const text of lines.length ? lines : ["  暂时没有什么要紧的事。"]) g.say(text);
}, { help: "查看江湖记事（当前要做的事）", passive: true });

/** Started quests, newest first: finished steps, then the current one. */
export function questLog(g) {
  const lines = [];
  for (const q of [...g.world.quests].reverse()) {
    if (!has(g.progress, q.id)) continue;
    const n = g.progress[q.id];
    if (n === q.steps.length) {
      lines.push(`【${q.title}】已完成` + (q.end ? `　${q.end}` : ""));
      continue;
    }
    lines.push(`【${q.title}】`);
    lines.push(...q.steps.slice(0, n).map((s) => `✓${g.stepText(s)}`));
    lines.push(`→${g.stepText(q.steps[n])}`);
  }
  return lines;
}

HELP.unshift(...HELP.splice(helpStart));
