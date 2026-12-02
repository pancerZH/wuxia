// Martial arts: effective levels, learning, practice, enabling, apprenticeship, meditation.
// A port of wuxia/engine/skills.py; all tuning numbers are at the top.

import { command, splitCount } from "./commands.js";
import { ATTRS, get } from "./model.js";
import { said, speech } from "./text.js";
import { div, maxBy, pysum, unique } from "./py.js";

export const UNARMED = "unarmed";
export const LEARN_JING = 5;        // 精神 per lesson / per reading
export const LEARN_POT = 1;         // 潜能 per lesson / per reading
export const PRACTICE_JING = 5;
export const IDLE_FORCE_SHARE = 0.5;  // an inner art that is not enabled still gives this share of its growth
export const JING_PER_LEVEL = 2;    // max 精神 grows with the level cap experience allows
export const JING_REGEN = 1;        // out of combat, 1/JING_REGEN of max 精神 comes back every tick
export const PRACTICE_NEILI = 5;
export const FIGHT_SHARE = 1.0;     // each round of a fight: one practice for every art in use and its basic skill
export const PERFORM_SHARE = 5;     // a perform used by hand in a fight: five practices for its art and basic skill
export const MAX_REPEAT = 50;
export const ATTR_LEVELS = 10;      // 膂力 / 根骨 / 身法 grow by one for every ten levels of the basic skill behind them
export const REALMS_PER_INT = 3;    // 悟性 grows by one for every three 境界 reached

/** Progress needed to go from `level` to `level + 1`; higher grades cost more. */
export const needPoints = (level, cost = 1.0) => Math.trunc((5 + div(level * level, 4)) * cost);

export const needFor = (world, skill, level) => needPoints(level, world.grades[skill.grade].cost);

export const enabledSkills = (world, a) => unique(Object.values(a.enabled)).map((s) => world.skills[s]);

export const unlocked = (a, skill) => skill.stages.filter((st) => get(a.skills, skill.id, 0) >= st.level);

const isPlayer = (a) => !a.npc;

/** What the player's arts add to the attributes they were born with. */
export function attrBonus(world, p) {
  const basic = (t) => get(p.skills, world.basics[t], 0);
  const attacks = Object.keys(world.basics).filter((t) => !["force", "dodge", "parry"].includes(t)).map(basic);
  const attack = attacks.length ? Math.max(...attacks) : 0;
  const realms = Object.keys(p.skills).reduce((n, s) => n + unlocked(p, world.skills[s]).length, 0);
  return {
    str: div(attack, ATTR_LEVELS), con: div(basic("force"), ATTR_LEVELS),
    dex: div(basic("dodge"), ATTR_LEVELS), int: div(realms, REALMS_PER_INT),
  };
}

/** An attribute as it stands now. NPCs are written with theirs as they are. */
export const attr = (world, a, name) => a.attrs[name] + (isPlayer(a) ? attrBonus(world, a)[name] : 0);

/** Sum of a passive trait over the enabled skills, stages, equipped gear, innate traits and states. */
export function trait(world, a, name) {
  const gear = (a.weapon ? get(world.items[a.weapon].traits || {}, name, 0) : 0)
    + (a.armor ? get(world.items[a.armor].traits || {}, name, 0) : 0);
  const innate = isPlayer(a) ? get(a.traits || {}, name, 0) : 0;
  return (
    pysum(enabledSkills(world, a).map((s) => get(s.traits, name, 0) + pysum(unlocked(a, s).map((st) => get(st.traits, name, 0)))))
    + gear + innate
    + pysum(Object.entries(a.effects).map(([e, [n]]) => get(world.effects[e].traits, name, 0) * n))
  );
}

/** [qi-xue, neili cap] that come from internal arts. */
export function forceGrowth(world, a) {
  const halfBasic = div(get(a.skills, world.basics.force, 0), 2);
  let hp = halfBasic * 6, neili = halfBasic * 10;
  for (const [sid, lv] of Object.entries(a.skills)) {
    const s = world.skills[sid];
    if (s.basic || !s.types.includes("force")) continue;
    const share = a.enabled.force === sid ? 1 : IDLE_FORCE_SHARE;
    hp += Math.trunc(lv * get(s.growth, "hp", 6) * share);
    neili += Math.trunc(lv * get(s.growth, "neili", 10) * share);
  }
  return [hp, neili];
}

export const neiliRegen = (world, a) => Math.trunc(trait(world, a, "neili_regen"));

/** Highest skill level the player's experience can support (integer cube root of exp*10). */
export function expCap(exp) {
  const v = exp * 10;
  let n = Math.round(v ** (1 / 3));
  while (n ** 3 > v) n -= 1;
  while ((n + 1) ** 3 <= v) n += 1;
  return Math.max(10, n);
}

export const learnGain = (world, p, rng) => 6 + div(attr(world, p, "int"), 2) + rng.randint(0, 4);

/** Effective level for a skill type: enabled special skill + half the basic skill. */
export function eff(world, a, type) {
  const basic = get(a.skills, get(world.basics, type, ""), 0);
  const special = get(a.enabled, type, undefined);
  return special ? get(a.skills, special, 0) + div(basic, 2) : div(basic, 2);
}

/** Neili one tick of meditation brings back: faster with a higher-grade inner art. */
export function meditateRate(world, a) {
  const grade = activeSkill(world, a, "force").grade;
  return 3 + div(eff(world, a, "force") * (1 + grade), 3);
}

export const neiliCap = (world, a) => Math.trunc(forceGrowth(world, a)[1] * (1 + trait(world, a, "neili_bonus") / 100));

export const attackType = (world, a) => (a.weapon ? world.items[a.weapon].skill_type : UNARMED);

export const activeSkill = (world, a, type) => world.skills[get(a.enabled, type, "") || world.basics[type]];

/** Recompute the derived maxima after attributes or skills change. */
export function refresh(world, p) {
  const base = 60 + attr(world, p, "con") * 6 + forceGrowth(world, p)[0];
  p.max_hp = Math.trunc(base * (1 + trait(world, p, "hp_bonus") / 100));
  p.max_jing = 40 + attr(world, p, "int") * 3 + expCap(p.exp) * JING_PER_LEVEL;
  p.hp = Math.min(p.hp, p.max_hp);
  p.jing = Math.min(p.jing, p.max_jing);
}

/** Add progress to a skill; true if it gained a level. At `cap` the progress stops just short. */
export function improve(g, skill, points, cap = null) {
  const p = g.player, w = g.world;
  const before = get(p.skills, skill.id, 0);
  let lv = before;
  let total = get(p.points, skill.id, 0) + points;
  const attrs = attrBonus(w, p);
  while (total >= needFor(w, skill, lv) && (cap === null || lv < cap)) {
    total -= needFor(w, skill, lv);
    lv += 1;
  }
  if (cap !== null && lv >= cap) total = Math.min(total, needFor(w, skill, lv) - 1);
  p.skills[skill.id] = lv;
  p.points[skill.id] = total;
  if (lv === before) return false;
  grown(g, skill, before, attrs);
  return true;
}

/** An art passed on (传功): the player knows it at `level` at once, if not already higher. */
export function grant(g, skill, level) {
  const p = g.player;
  const before = get(p.skills, skill.id, 0), attrs = attrBonus(g.world, p);
  if (before >= level) return;
  p.skills[skill.id] = level;
  p.points[skill.id] = 0;
  g.say(`你学会了「${skill.name}」，一下子就到了 ${level} 级！`, "gain");
  grown(g, skill, before, attrs);
}

/** After a skill went up from `before`: new maxima, and the realms and attributes gained. */
function grown(g, skill, before, attrs) {
  const p = g.player, w = g.world;
  refresh(w, p);
  for (const st of skill.stages) {
    if (before < st.level && st.level <= p.skills[skill.id]) {
      g.say(`【境界】你的「${skill.name}」到了 ${st.level} 级，领悟了「${st.name}」。${st.desc}`, "gain");
    }
  }
  const now = attrBonus(w, p);
  for (const [a, label] of Object.entries(ATTRS)) {
    if (now[a] > attrs[a]) g.say(`你的${label}提升了！（${attr(w, p, a)}）`, "gain");
  }
}

/** What fighting teaches: the basic skills grow up to what experience allows, the arts up to them. */
export function fightGain(g, types, share) {
  const p = g.player, w = g.world;
  const cap = expCap(p.exp), seen = new Set();
  for (const t of types) {
    if (!Object.hasOwn(w.basics, t)) continue;
    const basic = w.skills[w.basics[t]];
    const points = Math.max(1, Math.trunc((2 + div(get(p.skills, basic.id, 0), 4)) * share));
    for (const s of [basic, get(w.skills, get(p.enabled, t, "") || "", null)]) {
      if (!s || seen.has(s.id)) continue;
      seen.add(s.id);
      const limit = s === basic ? cap : Math.min(cap, get(p.skills, basic.id, 0));
      if (improve(g, s, points, limit)) g.say(`你在实战中对「${s.name}」有了新的领悟，升到了 ${p.skills[s.id]} 级！`, "gain");
    }
  }
}

const AUTO_WORDS = new Set(["auto", "挂机", "自动"]);
const AUTO_BATCH = 10;
const AUTO_BATCH_MAX = 80;

export function autoBatch(world, skill, level) {
  if (level < 20) return AUTO_BATCH;
  const cost = world.grades[skill.grade].cost;
  return Math.min(AUTO_BATCH_MAX, AUTO_BATCH + Math.trunc((level - 15) * cost));
}

export function autoSpeed(g, mode, skill) {
  const lv = get(g.player.skills, skill.id, 0);
  const jingCost = mode === "practice" ? PRACTICE_JING : LEARN_JING;
  return Math.min(autoBatch(g.world, skill, lv), Math.max(1, div(g.player.max_jing, jingCost)));
}

function count(args) {
  const [n, rest] = splitCount(args, MAX_REPEAT);
  return [n, rest.join(" ")];
}

/** [null, name] when 'auto'/'挂机'/'自动' is given, else [times, name]. */
function studyArgs(args) {
  if (args.length >= 2 && AUTO_WORDS.has(args.at(-1).toLowerCase())) return [null, args.slice(0, -1).join(" ")];
  if (args.length >= 2 && AUTO_WORDS.has(args[0].toLowerCase())) return [null, args.slice(1).join(" ")];
  return count(args);
}

/** Shared loop for learning from a teacher and reading a manual. */
function study(g, skill, times, limit, limitText, money = 0) {
  const p = g.player;
  let done = 0;
  for (let i = 0; i < times; i++) {
    const lv = get(p.skills, skill.id, 0);
    let reason = "";
    if (lv >= limit) reason = limitText;
    else if (lv >= expCap(p.exp)) reason = "你的实战经验不足，再学下去也领悟不了，先去江湖上历练历练吧。";
    else if (p.jing < LEARN_JING) reason = "你精神不济，先歇一歇再学吧。";
    else if (p.pot < LEARN_POT) reason = "你的潜能已经用完了，去江湖上多打几架，自然会有新的体会。";
    else if (p.money < money) reason = "你身上的银两不够付学费了。";
    if (reason) return [done, reason];
    p.jing -= LEARN_JING;
    p.pot -= LEARN_POT;
    p.money -= money;
    improve(g, skill, learnGain(g.world, p, g.rng));
    done += 1;
  }
  return [done, ""];
}

const levelText = (p, skill) => `「${skill.name}」现在是 ${get(p.skills, skill.id, 0)} 级。`;

export function canTeach(g, m, skillId) {
  const n = m.npc;
  const skillNeed = n.teach_needs ? get(n.teach_needs, skillId, []) : [];
  return n.teaches.includes(skillId)
    && g.check(n.teach_need)
    && g.check(skillNeed)
    && (!n.sect || g.player.sect === n.sect);
}

function matchTeacher(g, token) {
  const here = g.mobsHere().filter((m) => m.npc.teaches.length);
  return here.find((m) => [m.iid, m.npc.id, m.name].includes(token) || (m.npc.title && token === m.npc.title))
    ?? here.find((m) => token && (m.name.includes(token) || m.npc.title.includes(token))) ?? null;
}

const practiceBasic = (w, p, types) => w.skills[w.basics[maxBy(types, (t) => get(p.skills, w.basics[t], 0))]];

command(["learn", "学", "学习", "请教"], (g, args) => {
  const p = g.player;
  const [times, name] = studyArgs(args);
  let teacher = null;
  let skill = g.findSkill(name);
  if (!skill) {
    const tokens = name.trim().split(/\s+/).filter(Boolean);
    if (tokens.length >= 2) {
      const picked = matchTeacher(g, tokens[0]);
      if (picked) {
        teacher = picked;
        skill = g.findSkill(tokens.slice(1).join(" "));
      }
    }
  }
  if (!skill) {
    g.say("学什么？例如：学 基本剑法 10（或：学 基本剑法 挂机）", "warn");
    return;
  }
  const teachers = teacher
    ? (teacher.npc.teaches.includes(skill.id) ? [teacher] : [])
    : g.mobsHere().filter((m) => m.npc.teaches.includes(skill.id));
  if (!teachers.length) {
    g.say(teacher ? `${teacher.name}教不了你「${skill.name}」。` : `这里没有人能教你「${skill.name}」。`, "warn");
    return;
  }
  const eligible = teachers.filter((m) => canTeach(g, m, skill.id));
  let t;
  if (eligible.length) {
    t = maxBy(eligible, (m) => get(m.skills, skill.id, 0));
  } else {
    const sameSect = teachers.filter((m) => g.check(m.npc.teach_need) && (!m.npc.sect || p.sect === m.npc.sect));
    t = sameSect.length ? sameSect[0] : teachers[0];
    if (!g.check(t.npc.teach_need)) {
      g.say(said(t.name, t.npc.verb, t.npc.refuse_text || "这门功夫，眼下还不能教你。"), "say");
      return;
    }
    if (t.npc.sect && p.sect !== t.npc.sect) {
      g.say(`${t.name}摇头道：「你并非本门弟子，本门功夫不能外传。」`, "say");
      return;
    }
    const refuse = (t.npc.teach_refuse && get(t.npc.teach_refuse, skill.id, ""))
      || t.npc.refuse_text
      || "这门功夫火候或资历未到，眼下还不能教你。";
    g.say(said(t.name, t.npc.verb, refuse), "say");
    return;
  }
  if (times === null) {
    startTraining(g, "learn", skill.id, `向${t.name}学习「${skill.name}」`, t.iid);
    return;
  }
  const before = get(p.skills, skill.id, 0);
  const [done, reason] = study(g, skill, times, get(t.skills, skill.id, 0),
    `${t.name}的「${skill.name}」你已学得差不多了，往后要靠自己领悟。`, t.npc.price);
  if (done) {
    const fee = t.npc.price ? `付了 ${done * t.npc.price} 两学费，` : "";
    g.say(`你向${t.name}请教了 ${done} 次「${skill.name}」，${fee}` + levelText(p, skill),
      p.skills[skill.id] > before ? "gain" : "info");
  }
  if (reason) g.say(reason, "warn");
}, { help: "向师父或教头学武功，例如「学 基本剑法 10」或「学 基本剑法 挂机」" });

const bookTitle = (name) => (name.startsWith("《") ? name : `《${name}》`);

command(["read", "study", "研读", "读"], (g, args) => {
  const p = g.player;
  const [times, name] = studyArgs(args);
  const books = Object.fromEntries(Object.entries(p.inventory).filter(([i]) => g.world.items[i].kind === "book"));
  const book = name ? g.findItem(books, name) : null;
  if (!book) {
    g.say("你身上没有这样的秘籍。", "warn");
    return;
  }
  const title = bookTitle(book.name);
  if (book.need?.length && !g.check(book.need)) {
    g.say(book.need_text || `你翻开${title}细看，只觉其中法门艰深晦涩，以眼下的火候还参悟不透。`, "warn");
    return;
  }
  const skill = g.world.skills[book.skill];
  if (times === null) {
    startTraining(g, "read", book.id, `研读${title}`);
    return;
  }
  const before = get(p.skills, skill.id, 0);
  const [done, reason] = study(g, skill, times, book.cap, `${title}上的东西你都已经领会了。`);
  if (done) {
    g.say(`你翻开${book.name}研读了 ${done} 遍。` + levelText(p, skill), p.skills[skill.id] > before ? "gain" : "info");
  }
  if (reason) g.say(reason, "warn");
}, { help: "研读秘籍，例如「研读 刀谱 10」或「研读 刀谱 挂机」" });

/** A skill by id/name, or the skill enabled for a type given by id/name. */
function resolveSkill(g, token) {
  const w = g.world, p = g.player;
  for (const [t, label] of Object.entries(w.skill_types)) {
    if ((token === t || token === label) && Object.hasOwn(p.enabled, t)) return w.skills[p.enabled[t]];
  }
  return g.findSkill(token);
}

const typesOf = (p, sid) => Object.entries(p.enabled).filter(([, s]) => s === sid).map(([t]) => t);

command(["practice", "练", "练习"], (g, args) => {
  const p = g.player, w = g.world;
  const [times, name] = studyArgs(args);
  const skill = resolveSkill(g, name);
  if (!skill || !Object.hasOwn(p.skills, skill.id)) {
    g.say("你不会这门武功。", "warn");
    return;
  }
  if (skill.basic) {
    g.say("基本功夫只能向人请教，自己埋头苦练是练不出来的。", "warn");
    return;
  }
  const types = typesOf(p, skill.id);
  if (!types.length) {
    g.say(`你得先把「${skill.name}」激发了才能练习。`, "warn");
    return;
  }
  if (times === null) {
    startTraining(g, "practice", skill.id, `练习「${skill.name}」`);
    return;
  }
  const basic = practiceBasic(w, p, types);
  const basicLv = get(p.skills, basic.id, 0);
  const before = p.skills[skill.id];
  let done = 0, reason = "";
  for (let i = 0; i < times; i++) {
    const lv = p.skills[skill.id];
    if (lv >= basicLv) reason = `你的「${basic.name}」火候不够，再练「${skill.name}」也难有进境。`;
    else if (lv >= expCap(p.exp)) reason = "你的实战经验不足，练来练去总是不得要领。";
    else if (p.jing < PRACTICE_JING) reason = "你精神不济，练不下去了。";
    else if (p.neili < PRACTICE_NEILI) reason = "你的内力不够，练不下去了。打坐可以恢复内力。";
    if (reason) break;
    p.jing -= PRACTICE_JING;
    p.neili -= PRACTICE_NEILI;
    improve(g, skill, 2 + div(basicLv, 4) + g.rng.randint(0, 2));
    done += 1;
  }
  if (done) g.say(`你把「${skill.name}」练了 ${done} 遍。` + levelText(p, skill), p.skills[skill.id] > before ? "gain" : "info");
  if (reason) g.say(reason, "warn");
}, { help: "练习已激发的武学，例如「练 剑法 10」或「练 剑法 挂机」" });

command(["enable", "激发", "jifa"], (g, args) => {
  const p = g.player, w = g.world;
  if (!args.length) {
    g.say("你目前激发的武功：", "room");
    for (const [t, label] of Object.entries(w.skill_types)) {
      const name = Object.hasOwn(p.enabled, t) ? w.skills[p.enabled[t]].name : "（无）";
      g.say(`  ${label}：${name}  有效 ${eff(w, p, t)} 级`);
    }
    return;
  }
  const type = Object.entries(w.skill_types).find(([t, label]) => args[0] === t || args[0] === label)?.[0] ?? null;
  const rest = type ? args.slice(1).join(" ") : args.join(" ");
  if (type && ["none", "无", "取消"].includes(rest)) {
    delete p.enabled[type];
    refresh(w, p);
    g.say(`你不再激发任何${w.skill_types[type]}。`);
    return;
  }
  const skill = g.findSkill(rest);
  if (!skill || !Object.hasOwn(p.skills, skill.id)) {
    g.say("你不会这门武功。", "warn");
    return;
  }
  if (skill.basic) {
    g.say("基本功夫不需要激发。", "warn");
    return;
  }
  const types = type ? [type] : skill.types;
  if (type && !skill.types.includes(type)) {
    g.say(`「${skill.name}」不能当作${w.skill_types[type]}使用。`, "warn");
    return;
  }
  for (const t of types) p.enabled[t] = skill.id;
  refresh(w, p);
  g.say(`你以「${skill.name}」作为` + types.map((t) => w.skill_types[t]).join("、") + "。");
}, { help: "把武学激发到基本功夫上，例如「激发 剑法 武功名」；「激发」查看当前" });

command(["skills", "sk", "武功"], (g) => {
  const p = g.player, w = g.world;
  if (!Object.keys(p.skills).length) {
    g.say("你还什么武功都不会。", "dim");
    return;
  }
  g.say("你会的武功：", "room");
  for (const [sid, lv] of Object.entries(p.skills)) {
    const s = w.skills[sid];
    const used = typesOf(p, sid).map((t) => w.skill_types[t]);
    const mark = used.length ? `（激发为${used.join("、")}）` : "";
    g.say(`  ${s.name}（${w.grades[s.grade].name}）${lv} 级  进度 ${get(p.points, sid, 0)}/${needFor(w, s, lv)}${mark}`);
  }
}, { help: "查看自己会的武功", passive: true });

command(["apprentice", "拜师", "bai"], (g, args) => {
  const p = g.player, w = g.world;
  const m = g.needTarget(args, "拜");
  if (!m) return;
  const n = m.npc;
  if (!n.master) {
    g.say(`${m.name}连连摆手：「不敢当，不敢当。」`, "say");
    return;
  }
  if (p.sect === n.sect) {
    g.say(`你已经是${w.sects[n.sect]}的弟子了。`, "warn");
    return;
  }
  if (p.sect) {
    g.say(`你已是${w.sects[p.sect]}弟子，岂可另投他门？`, "warn");
    return;
  }
  if (n.requires_item && !Object.hasOwn(p.inventory, n.requires_item)) {
    g.say(`${m.name}说道：${speech(n.refuse_text || "你与本门无缘，请回吧。")}`, "say");
    return;
  }
  if (n.requires_item) {
    g.removeItem(n.requires_item);
    g.say(`你恭恭敬敬地把${w.items[n.requires_item].name}呈给${m.name}。`);
  }
  p.sect = n.sect;
  p.master = n.id;
  if (n.accept_text) g.say(`${m.name}说道：${speech(n.accept_text)}`, "say");
  g.say(`恭喜你成为${w.sects[n.sect]}弟子，师父是${m.name}！`, "gain");
  if (n.gift) {
    g.addItem(n.gift);
    g.say(`${m.name}送给你一件${w.items[n.gift].name}。`, "gain");
  }
}, { help: "拜某人为师" });

command(["meditate", "打坐", "dazuo"], (g) => {
  const p = g.player, w = g.world;
  if (g.fighting.length) {
    g.say("战斗中怎能打坐！", "warn");
    return;
  }
  const cap = neiliCap(w, p);
  if (cap <= 0) {
    g.say("你还不会内功，打坐也只是枯坐而已。先去学点「基本内功」吧。", "warn");
    return;
  }
  p.meditating = true;
  g.med_gain = 0;
  g.med_idle = p.neili >= p.max_neili && p.max_neili >= cap;
  if (g.med_idle) g.say("你的内力已满，内功修为也到了瓶颈，便只盘膝静坐，收摄心神……", "dim");
  else g.say("你盘膝坐下，闭目调息，运起内功……", "dim");
}, { help: "打坐运功，恢复内力并慢慢提高内力上限" });

export function meditateTick(g) {
  const p = g.player;
  g.runEvents("meditate");
  const cap = neiliCap(g.world, p);
  p.neili += meditateRate(g.world, p);
  if (p.neili >= p.max_neili) {
    const gain = Math.min(Math.max(0, cap - p.max_neili), 1 + div(eff(g.world, p, "force"), 10));
    p.max_neili += gain;
    g.med_gain += gain;
    p.neili = p.max_neili;
    if (p.max_neili >= cap && !g.med_idle && !g.training) stopMeditation(g, "你的内功修为已到瓶颈，再坐下去也没有长进了。");
  }
}

export function stopMeditation(g, reason = "") {
  g.player.meditating = false;
  const gain = g.med_gain ? `内力上限增加了 ${g.med_gain} 点。` : "";
  g.say(`${reason}你缓缓收功，站了起来。${gain}`, gain ? "gain" : "dim");
  g.med_gain = 0;
}

function startTraining(g, mode, target, label, teacher = "") {
  if (g.fighting.length) {
    g.say("战斗中没法挂机修习！", "warn");
    return;
  }
  g.training = [mode, target];
  g.train_teacher = teacher;
  const w = g.world;
  const skill = mode === "read" ? w.skills[w.items[target].skill] : w.skills[target];
  const speed = autoSpeed(g, mode, skill);
  g.say(`你开始挂机${label}（时间加速 ${speed}倍速）——精神足够时会自动修习，直至上限或潜能用尽。（点「停止挂机」或任意行动即可停止）`, "dim");
  trainTick(g);
}

function autoStudy(g, skill, limit, limitText, money, verb) {
  const p = g.player;
  const before = get(p.skills, skill.id, 0);
  let stopReason = "";
  const batch = autoBatch(g.world, skill, before);
  for (let i = 0; i < batch; i++) {
    const lv = get(p.skills, skill.id, 0);
    if (lv >= limit) stopReason = limitText;
    else if (lv >= expCap(p.exp)) stopReason = "你的实战经验不足，再学下去也领悟不了，先去江湖上历练历练吧。";
    else if (p.pot < LEARN_POT) stopReason = "你的潜能已经用完了，去江湖上多打几架，自然会有新的体会。";
    else if (p.money < money) stopReason = "你身上的银两不够付学费了。";
    else if (p.jing < LEARN_JING) break;
    if (stopReason) break;
    p.jing -= LEARN_JING;
    p.pot -= LEARN_POT;
    p.money -= money;
    improve(g, skill, learnGain(g.world, p, g.rng));
  }
  if (get(p.skills, skill.id, 0) > before) g.say(`挂机${verb}：「${skill.name}」升到了 ${p.skills[skill.id]} 级！`, "gain");
  if (stopReason) stopTraining(g, stopReason);
}

export function trainTick(g) {
  if (!g.training) return;
  const [mode, target] = g.training;
  const p = g.player, w = g.world;
  if (mode === "learn") {
    const skill = w.skills[target];
    let teachers;
    if (g.train_teacher) {
      const m = g.mobs[g.train_teacher];
      teachers = m && m.room === p.room && g.present(m) && canTeach(g, m, target) ? [m] : [];
    } else {
      teachers = g.mobsHere().filter((m) => canTeach(g, m, target));
    }
    if (!teachers.length) {
      stopTraining(g, `这里已经没有人能教你「${skill.name}」了。`);
      return;
    }
    const t = maxBy(teachers, (m) => get(m.skills, target, 0));
    autoStudy(g, skill, get(t.skills, target, 0), `${t.name}的「${skill.name}」你已学得差不多了，往后要靠自己领悟。`, t.npc.price, "学习");
  } else if (mode === "read") {
    if (!get(p.inventory, target, 0) || !Object.hasOwn(w.items, target) || w.items[target].kind !== "book") {
      stopTraining(g, "你身上已经没有那本秘籍了。");
      return;
    }
    const book = w.items[target];
    const title = bookTitle(book.name);
    if (book.need?.length && !g.check(book.need)) {
      stopTraining(g, book.need_text || `${title}太过艰深，眼下参悟不透。`);
      return;
    }
    autoStudy(g, w.skills[book.skill], book.cap, `${title}上的东西你都已经领会了。`, 0, "研读");
  } else if (mode === "practice") {
    const skill = w.skills[target];
    const types = typesOf(p, target);
    if (!Object.hasOwn(p.skills, target) || !types.length) {
      p.meditating = false;
      stopTraining(g, `你已经不再激发「${skill.name}」。`);
      return;
    }
    if (p.meditating) {
      if (p.neili < Math.max(p.max_neili, PRACTICE_NEILI)) return;
      p.meditating = false;
      g.med_gain = 0;
      g.say(`内力已复，继续挂机练习「${skill.name}」……`, "dim");
    }
    const basic = practiceBasic(w, p, types);
    const basicLv = get(p.skills, basic.id, 0);
    const before = p.skills[target];
    let stopReason = "";
    const batch = autoBatch(w, skill, before);
    for (let i = 0; i < batch; i++) {
      const lv = p.skills[target];
      if (lv >= basicLv) stopReason = `你的「${basic.name}」火候不够，再练「${skill.name}」也难有进境。`;
      else if (lv >= expCap(p.exp)) stopReason = "你的实战经验不足，练来练去总是不得要领。";
      else if (p.neili < PRACTICE_NEILI) {
        if (neiliCap(w, p) >= PRACTICE_NEILI) {
          p.meditating = true;
          g.med_gain = 0;
          g.med_idle = false;
          g.say("内力耗尽，暂且盘膝打坐调息，待内力回满后再继续练习……", "dim");
          break;
        }
        if (neiliRegen(w, p) <= 0) stopReason = "你的内力不够，练不下去了。先学点内功并打坐提升内力上限吧。";
        break;
      } else if (p.jing < PRACTICE_JING) break;
      if (stopReason) break;
      p.jing -= PRACTICE_JING;
      p.neili -= PRACTICE_NEILI;
      improve(g, skill, 2 + div(basicLv, 4) + g.rng.randint(0, 2));
    }
    if (p.skills[target] > before) g.say(`挂机练习：「${skill.name}」升到了 ${p.skills[target]} 级！`, "gain");
    if (stopReason) stopTraining(g, stopReason);
  }
}

export function stopTraining(g, reason = "") {
  if (!g.training) return;
  const [mode, target] = g.training;
  g.training = null;
  g.train_teacher = "";
  const w = g.world, p = g.player;
  const skill = mode === "read" ? w.skills[w.items[target].skill] : w.skills[target];
  g.say(`${reason}挂机修习结束，${levelText(p, skill)}`, reason ? "warn" : "dim");
}

export function trainingSpeed(g) {
  if (!g.training) return 0;
  const [mode, target] = g.training;
  const w = g.world;
  const skill = mode === "read" ? w.skills[w.items[target].skill] : w.skills[target];
  return autoSpeed(g, mode, skill);
}

export function trainingStatus(g) {
  if (!g.training) return "";
  const [mode, target] = g.training;
  const w = g.world, p = g.player;
  if (mode === "read") {
    const book = w.items[target];
    return `正在挂机研读${bookTitle(book.name)}（${get(p.skills, book.skill, 0)}/${book.cap} 级）……`;
  }
  const skill = w.skills[target];
  const lv = get(p.skills, target, 0);
  if (mode === "practice" && p.meditating) return `正在挂机练习「${skill.name}」（${lv} 级，打坐回内中）……`;
  return `正在挂机${mode === "learn" ? "学习" : "练习"}「${skill.name}」（${lv} 级）……`;
}

command(["stop", "停", "停止", "收功"], (g) => {
  let stopped = false;
  if (g.training) {
    stopTraining(g);
    stopped = true;
  }
  if (g.player.meditating) {
    stopMeditation(g);
    stopped = true;
  }
  if (!stopped) g.say("你眼下没有在打坐或挂机修习。", "dim");
}, { help: "停止当前的挂机修习或打坐", passive: true });
