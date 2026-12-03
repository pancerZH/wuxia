// Click menus built from game state (port of wuxia/ui/menus.py). Every choice ends up as an
// ordinary command string; bodies are HTML, with buttons that run commands in place.

import { usablePerforms } from "../engine/combat.js";
import { SAVE_SLOTS, itemBrief, playedLabel, stockLeft } from "../engine/game.js";
import { get, selfOnly } from "../engine/model.js";
import { div } from "../engine/py.js";
import { eff, needFor, trainingSpeed } from "../engine/skills.js";

export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** A button in a menu body that runs a command and keeps the menu open. */
export const run = (command, label) => `<button class="link" data-run="${esc(command)}">${esc(label)}</button>`;
/** ... or that closes the menu first (e.g. walking off somewhere). */
const leave = (command, label) => `<button class="link" data-leave="${esc(command)}">${esc(label)}</button>`;

const option = (label, command, extra = {}) => ({ label, command, stay: false, variant: "", submenu: null, ...extra });

const pct = (v) => `${Math.round(v * 100)}%`;
const signed = (v, text) => (v >= 0 ? "+" : "") + text;
const TRAITS = {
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

const traitsText = (traits) => Object.entries(traits).map(([k, v]) => TRAITS[k](v)).join("；");

const GRADE_COLORS = { green: "#7cc47f", dodgerblue: "#6aaee8", gold: "#e3bb55", red: "#e8674f" };
export function gradeLabel(w, grade) {
  const g = w.grades[grade];
  return g.color ? `<span style="color:${GRADE_COLORS[g.color] ?? g.color}">${esc(g.name)}</span>` : esc(g.name);
}

/** e.g. 命中时 35% 几率令对手「破绽」+1 层 */
const applyText = (w, applies, when) => applies.map((x) =>
  `${when}${x.chance < 1 ? ` ${pct(x.chance)} 几率` : ""}令${x.on_self ? "自身" : "对手"}「${w.effects[x.effect].name}」+${x.stacks} 层`).join("；");

function effectText(e) {
  const per = [...(e.dot ? [`每回合气血 -${e.dot}`] : []), ...Object.entries(e.traits).map(([k, v]) => traitsText({ [k]: v }))];
  return `「${e.name}」每层${per.join("，")}；最多 ${e.max} 层，叠上后持续 ${e.rounds} 回合`;
}

function performText(w, pf) {
  const parts = [pf.cost ? `内力 ${pf.cost}` : "不耗内力", `冷却 ${pf.cooldown} 回合`];
  if (selfOnly(pf)) {
    const effects = [pf.heal_pct ? `气血 +${pf.heal_pct}%` : "", pf.neili_pct ? `内力 +${pf.neili_pct}%` : "",
      pf.heal ? "疗伤" : "", pf.cleanse ? "解除晕眩和一切负面状态" : ""].filter(Boolean);
    if (effects.length) parts.push("对自己使用：" + effects.join("、"));
  } else {
    parts.push(pf.hits > 1 ? `连击 ${pf.hits} 次（每次 ${pf.mult} 倍）` : `威力 ${pf.mult} 倍`);
    if (pf.scale_effect && pf.scale_mult) {
      const efName = w.effects[pf.scale_effect].name;
      parts.push(pf.consume_effect ? `消耗「${efName}」每层威力 +${pf.scale_mult} 倍` : `每层「${efName}」威力 +${pf.scale_mult} 倍`);
    }
    if (pf.stun) parts.push(`令对手晕眩 ${pf.stun} 回合`);
  }
  if (pf.apply.length) parts.push(applyText(w, pf.apply, "施展后"));
  return parts.join("，");
}

/** The NPC behind a menu, while it is still here to talk to (it may have left). */
function here(g, iid) {
  const m = get(g.mobs, iid, null);
  return m && m.room === g.player.room && g.present(m) ? m : null;
}

const training = (g, mode, id) => g.training && g.training[0] === mode && g.training[1] === id;

export function npcMenu(g, iid) {
  const m = here(g, iid);
  if (!m) return null;
  const n = m.npc, opts = [];
  if (n.talk.length) opts.push(option("交谈", `talk ${iid}`, { stay: true }));
  if (g.topics(m).length) opts.push(option("打听…", "", { submenu: () => askMenu(g, iid) }));
  if (n.sells.length) opts.push(option("买卖…", "", { submenu: () => shopMenu(g, iid) }));
  if (n.teaches.length && g.check(n.teach_need)) opts.push(option("学艺…", "", { submenu: () => learnMenu(g, iid) }));
  if (n.master && g.player.sect !== n.sect) opts.push(option("拜师", `apprentice ${iid}`, { variant: "primary" }));
  if (n.can_fight) opts.push(option("动手", `kill ${iid}`, { variant: "danger" }));
  return { title: m.name, body: esc(g.describeMob(m)), options: opts };
}

export function askMenu(g, iid) {
  const m = here(g, iid);
  if (!m) return null;
  const replies = g.choice && g.choice[0] === "mob" && g.choice[1] === iid ? g.replies() : [];
  const opts = replies.map((r, i) => option(`答「${r.label}」`, `reply ${i + 1}`, { stay: true, variant: "reply" }));
  opts.push(...g.topics(m).map((t) => option(`问「${t}」`, `ask ${iid} ${t}`, { stay: true })));
  if (m.npc.teaches.length && g.check(m.npc.teach_need)) {
    opts.push(option("学艺…", "", { submenu: () => learnMenu(g, iid), variant: "primary" }));
  }
  const body = replies.length ? `${esc(m.name)}在等你回答。` : "想打听些什么？回答会显示在下面。";
  return { title: `向${m.name}打听`, body, options: opts };
}

export function shopMenu(g, iid) {
  const m = here(g, iid);
  if (!m) return null;
  const w = g.world, p = g.player;
  const buy = m.npc.sells.map((id) => {
    const it = w.items[id];
    const brief = itemBrief(w, it);
    const lock = it.kind === "book" && it.need?.length && !g.check(it.need) ? " · 眼下火候未到" : "";
    const sub = brief ? `<div class="dim">${esc(brief + lock)}</div>` : "";
    const left = stockLeft(p, m.npc, id);
    let actions;
    if (left === 0) {
      actions = `<span class="dim">（已售罄）</span>`;
    } else if (it.kind === "book" && Object.hasOwn(p.inventory, id)) {
      actions = `<span class="dim">（已有）</span>`;
    } else if (left !== null) {
      actions = `${run(`buy ${iid} ${id}`, "买")} <span class="dim">（余 ${left}）</span>`;
    } else if (["weapon", "armor", "book"].includes(it.kind)) {
      actions = run(`buy ${iid} ${id}`, "买");
    } else {
      actions = `${run(`buy ${iid} ${id}`, "买 1")} ${run(`buy ${iid} ${id} 5`, "买 5")}`;
    }
    return `<tr><td>${esc(it.name)}${sub}</td><td class="num">${it.value} 两</td><td>${actions}</td></tr>`;
  });
  const sellable = Object.entries(p.inventory).map(([i, n]) => [w.items[i], n]).filter(([it]) => it.value && !it.unique);
  const sell = sellable.map(([it, n]) => `<tr><td>${esc(it.name)} ×${n}</td><td class="num">${Math.max(1, div(it.value, 2))} 两</td>`
    + `<td>${run(`sell ${iid} ${it.id}`, "卖 1")} ${run(`sell ${iid} ${it.id} ${n}`, "全卖")}</td></tr>`);
  const body = `<p>你身上有 <b>${p.money}</b> 两银子。</p><h4>买</h4><table class="rows">${buy.join("")}</table>`
    + `<h4>卖</h4>${sell.length ? `<table class="rows">${sell.join("")}</table>` : "<p class=\"dim\">（没有能卖的东西）</p>"}`;
  return { title: `${m.name}的买卖`, body, options: [] };
}

export function learnMenu(g, iid) {
  const m = here(g, iid);
  if (!m) return null;
  const w = g.world, p = g.player;
  const stats = [
    `<span>潜能 <b>${p.pot}</b></span>`,
    `<span>精神 <b>${p.jing}/${p.max_jing}</b></span>`,
    `<span>银两 <b>${p.money}</b></span>`,
    ...(m.npc.price ? [`<span>学费每次 <b>${m.npc.price}</b> 两</span>`] : []),
  ];
  const rows = m.npc.teaches.map((sid) => {
    const s = w.skills[sid];
    const skillNeed = m.npc.teach_needs ? get(m.npc.teach_needs, sid, []) : [];
    let actions;
    if (g.check(skillNeed)) {
      const learningHere = training(g, "learn", sid) && (!g.train_teacher || g.train_teacher === iid);
      const auto = learningHere ? run("stop", "停止挂机") : run(`learn ${iid} ${sid} auto`, "挂机学");
      const speed = learningHere ? ` <small class="dim">（时间加速 ${trainingSpeed(g)}倍速）</small>` : "";
      actions = `${run(`learn ${iid} ${sid} 1`, "学 1 次")} ${run(`learn ${iid} ${sid} 10`, "学 10 次")} ${auto}${speed}`;
    } else {
      actions = `<span class="dim">（未达传授条件）</span> ${run(`learn ${iid} ${sid} 1`, "请教")}`;
    }
    return `<tr><td>${esc(s.name)}</td><td class="num">${get(p.skills, sid, 0)} / ${get(m.skills, sid, 0)} 级</td><td>${actions}</td></tr>`;
  });
  return { title: `向${m.name}学艺`, body: `<div class="menu-stats">${stats.join("")}</div><table class="rows">${rows.join("")}</table>`, options: [] };
}

export function groundMenu(g, itemId) {
  if (!get(g.groundHere(), itemId, 0)) return null;
  const it = g.world.items[itemId];
  return { title: it.name, body: esc(g.describeItem(it)), options: [option("捡起来", `get ${itemId}`, { variant: "primary" })] };
}

export function propMenu(g, propId) {
  const pr = g.propsHere().find((x) => x.id === propId);
  if (!pr) return null;
  const ref = `${g.player.room}:${pr.id}`;
  const replies = g.choice && g.choice[0] === "prop" && g.choice[1] === ref ? g.replies() : [];
  const opts = replies.map((r, i) => option(`答「${r.label}」`, `reply ${i + 1}`, { stay: true, variant: "reply" }));
  opts.push(...g.propVerbs(pr).map((verb) => option(verb, `inspect ${pr.id} ${verb}`, { stay: true })));
  return { title: pr.name, body: esc(pr.desc), options: opts };
}

export function itemMenu(g, itemId) {
  const p = g.player;
  if (!get(p.inventory, itemId, 0)) return null;
  const it = g.world.items[itemId], opts = [];
  if (it.kind === "weapon" || it.kind === "armor") {
    const worn = itemId === p.weapon || itemId === p.armor;
    opts.push(option(worn ? "卸下" : "装备", `${worn ? "unwield" : "wield"} ${itemId}`, { stay: true }));
  }
  if (it.kind === "drug") opts.push(option("服用", `eat ${itemId}`, { stay: true, variant: "success" }));
  if (it.money) {
    opts.push(option("打开", `open ${itemId}`, { stay: true, variant: "success" }));
    if (p.inventory[itemId] > 1) opts.push(option("全部打开", `open ${itemId} ${p.inventory[itemId]}`, { stay: true }));
  }
  if (it.kind === "book") {
    if (it.need?.length && !g.check(it.need)) {
      opts.push(option("翻阅（火候未到）", `read ${itemId} 1`, { stay: true }));
    } else {
      opts.push(option("研读 1 遍", `read ${itemId} 1`, { stay: true }), option("研读 10 遍", `read ${itemId} 10`, { stay: true }));
      opts.push(training(g, "read", itemId) ? option("停止挂机", "stop", { stay: true, variant: "warning" })
        : option("挂机研读", `read ${itemId} auto`, { stay: true, variant: "primary" }));
    }
  }
  if (!it.unique) opts.push(option("丢掉", `drop ${itemId}`, { variant: "danger" }));
  let body = esc(g.describeItem(it)) + `\n\n你有 ${p.inventory[itemId]} 件。`;
  if (it.kind === "book" && training(g, "read", itemId)) {
    body += `\n<small class="dim">（正在挂机研读 · 时间加速 ${trainingSpeed(g)}倍速）</small>`;
  }
  return { title: it.name, body, options: opts };
}

export function skillMenu(g, skillId) {
  const w = g.world, p = g.player;
  if (!Object.hasOwn(p.skills, skillId)) return null;
  const s = w.skills[skillId], lv = p.skills[skillId];
  const lines = [`<b>${gradeLabel(w, s.grade)}</b>　${lv} 级　进度 ${get(p.points, skillId, 0)}/${needFor(w, s, lv)}　`
    + `类型：${s.types.map((t) => w.skill_types[t]).join("、")}`, esc(s.desc)];
  if (s.types.includes("force") && !s.basic) {
    lines.push(`每级气血上限 +${get(s.growth, "hp", 6)}、内力上限 +${get(s.growth, "neili", 10)}，`
      + `不激发时只算一半；激发后打坐回复内力是基本内功的 ${1 + s.grade} 倍`);
  }
  if (Object.keys(s.traits).length || s.on_hit.length || (s.on_hurt || []).length) {
    lines.push("特效：" + [traitsText(s.traits), applyText(w, s.on_hit, "命中时"), applyText(w, s.on_hurt || [], "受击时")].filter(Boolean).join("；") + "。");
  }
  if (s.moves.length) lines.push("", "招式：" + s.moves.map((mv) => `「${esc(mv.name)}」`).join("、"));
  if (s.perform) lines.push(`绝招：「${esc(s.perform.name)}」 ${performText(w, s.perform)}`);
  if (s.stages.length) {
    lines.push("");
    for (const st of s.stages) {
      const got = lv >= st.level;
      const extra = [traitsText(st.traits), applyText(w, st.on_hit, "命中时"), applyText(w, st.on_hurt || [], "受击时")].filter(Boolean).join("；");
      const head = `${st.level} 级「${esc(st.name)}」${got ? "（已领悟）" : ""}`;
      const body = esc(st.desc) + (extra ? `（${extra}）` : "");
      lines.push(got ? `<b>${head}</b>　${body}` : `<span class="dim">${head}　${body}</span>`);
    }
  }
  const applies = [...s.on_hit, ...(s.on_hurt || []), ...s.stages.flatMap((st) => [...st.on_hit, ...(st.on_hurt || [])]), ...(s.perform ? s.perform.apply : [])];
  const effects = [...new Set([...applies.map((x) => x.effect), ...(s.perform?.scale_effect ? [s.perform.scale_effect] : [])])];
  if (effects.length) lines.push("", ...effects.map((e) => `<span class="dim">${esc(effectText(w.effects[e]))}</span>`));
  const opts = [];
  if (!s.basic) {
    for (const t of s.types) {
      opts.push(p.enabled[t] === skillId ? option(`取消激发为${w.skill_types[t]}`, `enable ${t} none`, { stay: true })
        : option(`激发为${w.skill_types[t]}`, `enable ${t} ${skillId}`, { stay: true, variant: "primary" }));
    }
    const isEnabled = Object.values(p.enabled).includes(skillId);
    if (isEnabled) {
      opts.push(option("练习 1 遍", `practice ${skillId} 1`, { stay: true }), option("练习 10 遍", `practice ${skillId} 10`, { stay: true }));
      opts.push(training(g, "practice", skillId) ? option("停止挂机", "stop", { stay: true, variant: "warning" })
        : option("挂机练习", `practice ${skillId} auto`, { stay: true, variant: "primary" }));
    }
    if (s.perform && selfOnly(s.perform) && isEnabled) {
      opts.push(option(`施展「${s.perform.name}」`, `perform ${skillId}`, { stay: true, variant: "success" }));
    }
  }
  if (training(g, "practice", skillId)) {
    lines.push("", `<small class="dim">（正在挂机练习 · 时间加速 ${trainingSpeed(g)}倍速）</small>`);
  }
  return { title: s.name, body: lines.join("\n"), options: opts };
}

export function performMenu(g) {
  const p = g.player;
  const opts = usablePerforms(g).map((s) => {
    const cd = get(p.cooldowns, s.id, 0);
    return option(`${s.perform.name}（${cd ? `冷却 ${cd} 回合` : `内力 ${s.perform.cost}`}）`, `perform ${s.id}`, { variant: "warning" });
  });
  return { title: "施展绝招", body: opts.length ? "" : "你现在没有可以施展的绝招。", options: opts };
}

/** The places already visited, by area; clicking one walks there. */
export function travelMenu(g) {
  const w = g.world, p = g.player, areas = {};
  for (const r of Object.values(w.rooms)) {  // in the order the world lists them
    if (!p.visited.includes(r.id)) continue;
    (areas[r.area || "别处"] ??= []).push(r.id === p.room ? `<span class="here">${esc(r.name)}</span>` : leave(`goto ${r.id}`, r.name));
  }
  const body = "<p>点一个去过的地方，一路走过去；路上有人动手就停下。</p>"
    + Object.entries(areas).map(([area, names]) => `<h4>${esc(area)}</h4><div class="places">${names.join("")}</div>`).join("");
  return { title: "去往", body, options: [] };
}

export function drugMenu(g) {
  const w = g.world, p = g.player;
  const drugs = Object.entries(p.inventory).filter(([i]) => w.items[i].kind === "drug");
  return {
    title: "服药", body: drugs.length ? "" : "你身上没有药。",
    options: drugs.map(([i, n]) => option(`${w.items[i].name} ×${n}`, `eat ${i}`, { variant: "success" })),
  };
}

/** Manual save/load slots beside automatic saving, and moving saves in and out as files. */
export function saveMenu(g, storage) {
  const p = g.player;
  const rows = [];
  for (let slot = 1; slot <= SAVE_SLOTS; slot++) {
    const info = storage.summary(slot, g.world);
    rows.push(`<tr><td><b>存档位 ${slot}</b></td><td>${info ? esc(info) : "<span class=\"dim\">（空）</span>"}</td>`
      + `<td>${run(`save ${slot}`, "存入")}${info ? leave(`load ${slot}`, "读取")
        + `<button class="link danger" data-ui="delete:${slot}">删除</button>` : ""}</td></tr>`);
  }
  const body = `<div class="menu-bar"><span>当前：<b>${esc(p.name)}</b> · ${esc(g.room.name)} · ${playedLabel(p.played)}</span>${run("save", "快速存档")}</div>`
    + "<p class=\"dim\">进度每次行动后都会自动保存在本浏览器里。重要抉择前可先存入手动存档位，随时读取，体验不同路线与结局。</p>"
    + `<table class="rows save-rows">${rows.join("")}</table>`
    + "<p class=\"dim\">存档文件与终端版通用：可以导出备份，或导入终端版的存档接着玩。</p>"
    + "<div class=\"menu-links\"><button class=\"link\" data-ui=\"export\">导出存档文件</button><button class=\"link\" data-ui=\"import\">导入存档文件</button>"
    + "<button class=\"link danger\" data-ui=\"restart\">重新开始</button></div>";
  return { title: "存/读档", body, options: [] };
}

export const typeSummary = (g) => Object.entries(g.world.skill_types).map(([t, label]) => `${label}${eff(g.world, g.player, t)}`).join("　");
export const typeSummaryHtml = (g) => Object.entries(g.world.skill_types)
  .map(([t, label]) => `<span class="nowrap">${esc(label)} <b>${eff(g.world, g.player, t)}</b></span>`).join("");
