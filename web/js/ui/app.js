// The web page: clicks and typed text both become engine commands (port of wuxia/ui/app.py
// and widgets.py). The page redraws itself from the game state after every command and tick.

import { usablePerforms } from "../engine/combat.js";
import { Game, SAVE_SLOTS, newPlayer, playedLabel, playerFromSave, questLog, rollAttrs, savedPlayer } from "../engine/game.js";
import { ATTRS, DIRECTIONS, get, makeWorld } from "../engine/model.js";
import { Rng } from "../engine/py.js";
import { attr, needFor, refresh, trainingSpeed, trainingStatus } from "../engine/skills.js";
import * as menus from "./menus.js";
import { esc, gradeLabel, typeSummaryHtml } from "./menus.js";

const ATTR_HINTS = { str: "伤害", con: "气血", dex: "闪避", int: "学武" };
const LOG_LIMIT = 400;
const FEEDBACK_LINES = 6;
const AUTOSAVE_TICKS = 10;
const MAX_CATCH_UP = 60;   // ticks run at once after the tab was throttled in the background

const $ = (sel) => document.querySelector(sel);
const rng = new Rng();
let world = null, game = null, storage = null;
let areaArt = {};   // area -> picture in the game page's img/
let ticksSinceSave = 0, onlyEnabled = false, roomCompact = false, lastRoomId = null;
const typed = [];   // command history for the arrow keys
let typedAt = 0;

// ---------- saves in localStorage ----------

function makeStorage(name) {
  const key = (slot) => `wuxia.${name}.${slot ?? "auto"}`;
  let warned = false;
  const read = (slot) => {
    try {
      return JSON.parse(localStorage.getItem(key(slot)) || "null");
    } catch {
      return null;
    }
  };
  return {
    save(player, slot = null) {
      try {
        localStorage.setItem(key(slot), JSON.stringify({ at: Date.now(), player: savedPlayer(player) }));
        warned = false;
      } catch (e) {
        if (!warned) toast(`保存失败：${e.message}。可以在「存/读档」里导出存档文件备份。`);
        warned = true;
      }
    },
    load: (slot) => read(slot)?.player ?? null,
    clear: (slot) => localStorage.removeItem(key(slot)),
    summary(slot, w) {
      const data = read(slot);
      if (!data?.player) return null;
      const p = data.player;
      const room = get(w.rooms, p.room, null)?.name ?? p.room;
      return `${p.name || "无名"} · ${room} · ${playedLabel(p.played)}`;
    },
  };
}

function autosave() {
  if (!game) return;
  ticksSinceSave = 0;
  storage.save(game.player);
}

// ---------- drawing ----------

/** Set an element's HTML, changing only what differs: buttons under the mouse stay put. */
function morph(el, html) {
  if (el._html === html) return;
  el._html = html;
  const tpl = document.createElement("template");
  tpl.innerHTML = html;
  patch(el, tpl.content);
}

function patch(a, b) {
  const olds = [...a.childNodes], news = [...b.childNodes];
  news.forEach((y, i) => {
    const x = olds[i];
    if (!x) a.appendChild(y);
    else if (x.nodeType !== y.nodeType || x.nodeName !== y.nodeName) a.replaceChild(y, x);
    else if (x.nodeType === Node.TEXT_NODE) {
      if (x.data !== y.data) x.data = y.data;
    } else if (x.nodeType === Node.ELEMENT_NODE) {
      for (const { name } of [...x.attributes]) if (!y.hasAttribute(name)) x.removeAttribute(name);
      for (const { name, value } of [...y.attributes]) if (x.getAttribute(name) !== value) x.setAttribute(name, value);
      patch(x, y);
    }
  });
  for (let i = olds.length - 1; i >= news.length; i--) a.removeChild(olds[i]);
}

const btn = (attrs, label, cls = "") => `<button class="chip ${cls}" ${attrs}>${esc(label)}</button>`;

function updateRoomMore() {
  const room = $("#room"), more = $("#room-more");
  if (!room || !more) return;
  more.hidden = room.scrollHeight - room.scrollTop - room.clientHeight <= 6;
}

function drawRoom() {
  const g = game, r = g.room, w = g.world;
  const art = get(areaArt, r.area, "");
  const banner = $("#banner");
  const url = art ? `url("img/${art}.webp")` : "none";
  if (banner.dataset.art !== url) {
    banner.dataset.art = url;
    banner.style.backgroundImage = url;
  }
  const toggleBtn = `<button class="room-compact-btn" type="button" data-ui="toggle-room">${roomCompact ? "展开描述" : "收起描述"}</button>`;
  morph($("#room-title"), `<h2>${esc(r.name)}</h2>${r.area ? `<span>${esc(r.area)}</span>` : ""}${toggleBtn}`);
  $("#topbar-room").textContent = r.area ? `${r.name} · ${r.area}` : r.name;
  const exits = Object.entries(g.exits()).map(([d, dest]) =>
    btn(`data-cmd="go ${d}"`, `${DIRECTIONS[d]} · ${w.rooms[dest].name}`, g.open(d) ? "exit" : "exit locked"));
  const lines = [`<p class="desc">${esc(r.desc)}</p>`, `<div class="row-label"><b>出口</b>${exits.join("") || "无"}</div>`];
  const people = g.mobsHere().map((m) =>
    btn(`data-npc="${esc(m.iid)}"`, m.name, g.fighting.includes(m.iid) ? "npc fighting" : m.npc.aggressive ? "npc hostile" : "npc"));
  if (people.length) lines.push(`<div class="row-label"><b>人物</b>${people.join("")}</div>`);
  const props = g.propsHere().map((pr) => btn(`data-prop="${esc(pr.id)}"`, pr.name, "prop"));
  if (props.length) lines.push(`<div class="row-label"><b>景物</b>${props.join("")}</div>`);
  const things = Object.entries(g.groundHere()).map(([i, n]) => btn(`data-ground="${esc(i)}"`, w.items[i].name + (n > 1 ? `×${n}` : ""), "thing"));
  if (things.length) lines.push(`<div class="row-label"><b>地上</b>${things.join("")}</div>`);
  morph($("#room-body"), lines.join(""));
  if (r.id !== lastRoomId) {
    lastRoomId = r.id;
    $("#room").scrollTop = 0;
  }
  updateRoomMore();
}

function bar(value, max, cls) {
  const share = max > 0 ? Math.max(0, Math.min(1, value / max)) : 0;
  return `<div class="bar ${cls}"><div style="width:${(share * 100).toFixed(1)}%"></div><span>${Math.max(0, value)}/${max}</span></div>`;
}

function effectTags(a) {
  const w = game.world;
  return Object.entries(a.effects).map(([e, [n]]) => `<span class="${w.effects[e].buff ? "buff" : "debuff"}">${esc(w.effects[e].name)}×${n}</span>`);
}

function effectsLine(a) {
  const parts = effectTags(a);
  return parts.length ? `<div class="effects">状态 ${parts.join(" ")}</div>` : "";
}

function drawStatus() {
  const g = game, p = g.player, w = g.world;
  const sect = get(w.sects, p.sect, "无门无派");
  const master = p.master ? ` · 师父 ${esc(w.npcs[p.master].name)}` : "";
  const html = [
    `<h3>${esc(p.name)} <small>${esc(sect)}${master}</small></h3>`,
    `<div class="meter"><label>气血</label>${bar(p.hp, p.max_hp, "hp")}</div>`,
    `<div class="meter"><label>内力</label>${bar(p.neili, p.max_neili, "neili")}</div>`,
    `<div class="meter"><label>精神</label>${bar(p.jing, p.max_jing, "jing")}</div>`,
    `<div class="stats">${Object.entries(ATTRS).map(([a, label]) => `<span>${label} <b>${attr(w, p, a)}</b></span>`).join("")}</div>`,
    `<div class="stats"><span>经验 <b>${p.exp}</b></span><span>潜能 <b>${p.pot}</b></span><span>银两 <b>${p.money}</b></span></div>`,
    Object.keys(w.vars).length ? `<div class="stats">${Object.entries(w.vars).map(([k, label]) => `<span>${esc(label)} <b>${get(p.vars, k, 0)}</b></span>`).join("")}</div>` : "",
    `<div class="stats"><span>兵器 ${esc(p.weapon ? w.items[p.weapon].name : "空手")}</span><span>护具 ${esc(p.armor ? w.items[p.armor].name : "无")}</span></div>`,
    p.meditating && !g.training ? `<div class="busy neili">正在打坐运功……</div>` : "",
    trainingStatus(g) ? `<div class="busy">${esc(trainingStatus(g))}${trainingSpeed(g) ? ` <small class="speed">时间加速 ${trainingSpeed(g)}倍速</small>` : ""}</div>` : "",
    effectsLine(p),
    ...g.fighting.map((iid) => {
      const m = g.mobs[iid];
      return `<div class="foe"><h4>对手 ${esc(m.name)}</h4><div class="meter"><label>气血</label>${bar(m.hp, m.max_hp, "hp")}</div>${effectsLine(m)}</div>`;
    }),
  ];
  morph($("#status"), html.join(""));
}

function drawInventory() {
  const p = game.player, w = game.world;
  const items = Object.entries(p.inventory).map(([iid, n]) => {
    const worn = iid === p.weapon || iid === p.armor ? `<span class="worn">已装备</span>` : "";
    return `<li><button class="link" data-item="${esc(iid)}">${esc(w.items[iid].name)}${n > 1 ? ` ×${n}` : ""}</button>${worn}</li>`;
  });
  morph($("#tab-inv"), items.length ? `<ul class="list">${items.join("")}</ul>` : `<p class="dim">身上空空如也。</p>`);
}

function drawSkills() {
  const p = game.player, w = game.world;
  const html = [`<div class="type-summary dim"><span>有效等级：</span>${typeSummaryHtml(game)}</div>`];
  if (!Object.keys(p.skills).length) {
    html.push(`<p class="dim">还什么武功都不会。四处走走，找人请教些基本功夫吧。</p>`);
    morph($("#tab-skills"), html.join(""));
    return;
  }
  const row = (sid) => {
    const s = w.skills[sid], lv = p.skills[sid];
    const used = Object.entries(p.enabled).filter(([, x]) => x === sid).map(([t]) => w.skill_types[t]);
    return `<tr><td><button class="link" data-skill="${esc(sid)}">${esc(s.name)}</button>${s.basic ? "" : ` <small>${gradeLabel(w, s.grade)}</small>`}</td>`
      + `<td class="num">${lv} 级</td><td class="num dim">${get(p.points, sid, 0)}/${needFor(w, s, lv)}</td>`
      + `<td class="used">${used.length ? `→${esc(used.join("、"))}` : ""}</td></tr>`;
  };
  const basics = Object.keys(p.skills).filter((sid) => w.skills[sid].basic);
  const enabled = new Set(Object.values(p.enabled));
  const arts = Object.keys(p.skills).filter((sid) => !w.skills[sid].basic);
  arts.sort((a, b) => Number(!enabled.has(a)) - Number(!enabled.has(b)));
  const hidden = onlyEnabled ? arts.filter((sid) => !enabled.has(sid)) : [];
  const shown = arts.filter((sid) => !hidden.includes(sid));
  html.push(`<button class="chip" data-ui="toggle-skills">${onlyEnabled ? "显示全部武学" : "隐藏未激发的武学"}</button>`);
  if (basics.length) html.push(`<h4>基本功夫</h4><table class="skills">${basics.map(row).join("")}</table>`);
  if (arts.length) {
    html.push(`<h4>武学</h4>`, shown.length ? `<table class="skills">${shown.map(row).join("")}</table>` : `<p class="dim">还没有激发任何武学。</p>`);
    if (hidden.length) html.push(`<p class="dim">另有 ${hidden.length} 门未激发，已隐藏。</p>`);
  }
  morph($("#tab-skills"), html.join(""));
}

function drawQuests() {
  const lines = questLog(game);
  const cls = { "【": "q-title", "✓": "q-done", "→": "q-now" };
  morph($("#tab-quests"), lines.length ? lines.map((l) => `<p class="${cls[l[0]] ?? ""}">${esc(l)}</p>`).join("")
    : `<p class="dim">暂时没有什么要紧的事。</p>`);
}

function drawActions() {
  const g = game;
  const peace = [["look", "观察"], ["meditate", "打坐"], ...(g.training ? [["stop", "停止挂机", "warning"]] : []),
    ["travel", "去往"], ["save", "存/读档"], ["help", "帮助"]];
  const war = [...(g.held ? [["kill", "动手", "primary"]] : []), ["perform", "绝招", "warning"], ["drug", "服药", "success"], ["flee", "逃跑", "danger"]];
  morph($("#actions"), (g.fighting.length ? war : peace).map(([act, label, v = ""]) =>
    `<button class="btn ${v}" data-act="${act}">${label}</button>`).join(""));
}

/** Narrow screens: the health bars that matter right now, above the buttons. */
function drawHud() {
  const p = game.player;
  const rows = [`<div class="hud-row"><span>气血</span>${bar(p.hp, p.max_hp, "hp")}<span>内力</span>${bar(p.neili, p.max_neili, "neili")}</div>`];
  if (game.fighting.length) {
    const m = game.mobs[game.fighting[0]];
    rows.push(`<div class="hud-row foe"><span>${esc(m.name)}</span>${bar(m.hp, m.max_hp, "hp")}</div>`);
    const pFx = effectTags(p), mFx = effectTags(m);
    if (pFx.length || mFx.length) {
      const segs = [];
      if (pFx.length) segs.push(`<span>自身 ${pFx.join(" ")}</span>`);
      if (mFx.length) segs.push(`<span>${esc(m.name)} ${mFx.join(" ")}</span>`);
      rows.push(`<div class="hud-effects">${segs.join(" · ")}</div>`);
    }
  }
  morph($("#hud"), rows.join(""));
}

function drawAll() {
  if (!game) return;
  drawHud();
  drawRoom();
  drawStatus();
  drawInventory();
  drawSkills();
  drawQuests();
  drawActions();
}

const msgHtml = (m) => `<p class="msg k-${m.kind}">${esc(m.text)}</p>`;

function log(msgs) {
  if (!msgs.length) return;
  const el = $("#log");
  const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  el.insertAdjacentHTML("beforeend", msgs.map(msgHtml).join(""));
  while (el.childElementCount > LOG_LIMIT) el.firstElementChild.remove();
  if (atBottom) el.scrollTop = el.scrollHeight;
}

let toastTimer = 0;
function toast(text) {
  const el = $("#toast");
  el.textContent = text;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 6000);
}

// ---------- commands, ticks and menus ----------

function runCommand(line, echo = false) {
  if (!game) return [];
  const msgs = game.do(line);
  autosave();
  log([...(echo ? [{ text: `› ${line}`, kind: "dim" }] : []), ...msgs]);
  drawAll();
  return msgs;
}

const stack = [];   // open menus: { build, menu, feedback }

function openMenu(build) {
  stack.push({ build, menu: null, feedback: [] });
  drawMenu();
}

function closeMenu() {
  stack.pop();
  drawMenu();
}

/** Draw the top menu from the game state; one that has nothing to show any more closes. */
function drawMenu() {
  const top = stack.at(-1);
  if (!top) {
    $("#modal").hidden = true;
    focusInput();
    return;
  }
  top.menu = top.build();
  if (!top.menu) {
    closeMenu();
    return;
  }
  $("#modal").hidden = false;
  showMenu(top);
}

let shownTop = null;

function showMenu(top) {
  const { menu, feedback } = top;
  const body = $("#menu-body"), fb = $("#menu-feedback");
  if (shownTop !== top) {  // another menu: start at its top
    shownTop = top;
    body.scrollTop = 0;
  }
  morph($("#menu-title"), esc(menu.title));
  body.hidden = !menu.body;
  morph(body, menu.body);
  fb.hidden = !feedback.length;
  const before = fb._html;
  morph(fb, feedback.map(msgHtml).join(""));
  if (fb._html !== before) fb.scrollTop = fb.scrollHeight;
  morph($("#menu-options"), menu.options.map((o, i) =>
    `<button class="btn ${o.variant}" data-opt="${i}">${esc(o.label)}</button>`).join("")
    + `<button class="btn" data-opt="close">关闭</button>`);
}

/** Run a command from inside a menu, keep it open and show what came of it. */
function runInMenu(command) {
  const top = stack.at(-1);
  top.feedback = [...top.feedback, ...runCommand(command)].slice(-FEEDBACK_LINES);
  drawMenu();
}

/** After a tick: new numbers (e.g. 精神 coming back), and what happened, in the open menu. */
function refreshMenu(msgs) {
  const top = stack.at(-1);
  if (!top) return;
  if (msgs.length) top.feedback = [...top.feedback, ...msgs].slice(-FEEDBACK_LINES);
  const menu = top.build();
  if (!menu) return;  // closes on the player's next action, not under the mouse
  top.menu = menu;
  showMenu(top);
}

function tick() {
  if (!game || (stack.length && game.fighting.length)) return false;  // a fight waits while a menu is open
  const msgs = game.tick();
  if (++ticksSinceSave >= AUTOSAVE_TICKS) autosave();
  return msgs;
}

let lastTick = performance.now();
setInterval(() => {
  const now = performance.now();
  const due = Math.floor((now - lastTick) / 1000);
  if (due <= 0) return;
  lastTick = due > MAX_CATCH_UP ? now : lastTick + due * 1000;
  const msgs = [];
  for (let i = 0; i < Math.min(due, MAX_CATCH_UP); i++) {
    const out = tick();
    if (out === false) break;
    msgs.push(...out);
  }
  if (!game) return;
  log(msgs);
  drawAll();
  refreshMenu(msgs);
}, 250);

function focusInput() {
  if (game && matchMedia("(pointer: fine)").matches) $("#cmd").focus({ preventScroll: true });
}

function action(act) {
  const g = game;
  if (act === "perform") {
    const choices = usablePerforms(g);
    if (choices.length === 1) runCommand(`perform ${choices[0].id}`);
    else openMenu(() => menus.performMenu(g));
  } else if (act === "drug") openMenu(() => menus.drugMenu(g));
  else if (act === "travel") openMenu(() => menus.travelMenu(g));
  else if (act === "save") openMenu(() => menus.saveMenu(g, storage));
  else runCommand(act);
}

document.addEventListener("click", (e) => {
  const el = e.target.closest("button");
  if (!el) {
    if (e.target.id === "modal") closeMenu();
    return;
  }
  const d = el.dataset;
  if (d.opt !== undefined) {
    const top = stack.at(-1);
    if (d.opt === "close" || !top?.menu) return closeMenu();
    const opt = top.menu.options[Number(d.opt)];
    if (!opt) return;
    if (opt.submenu) openMenu(opt.submenu);
    else if (opt.stay) runInMenu(opt.command);
    else {
      closeMenu();
      runCommand(opt.command);
    }
  } else if (d.run) runInMenu(d.run);
  else if (d.leave) {
    closeMenu();
    runCommand(d.leave);
  } else if (d.cmd) runCommand(d.cmd);
  else if (d.npc) openMenu(() => menus.npcMenu(game, d.npc));
  else if (d.prop) openMenu(() => menus.propMenu(game, d.prop));
  else if (d.ground) openMenu(() => menus.groundMenu(game, d.ground));
  else if (d.item) openMenu(() => menus.itemMenu(game, d.item));
  else if (d.skill) openMenu(() => menus.skillMenu(game, d.skill));
  else if (d.act) action(d.act);
  else if (d.tab) showTab(d.tab);
  else if (d.ui) uiAction(d.ui);
  else return;
  if (!stack.length && !d.tab) focusInput();
});

function showTab(name) {
  for (const t of document.querySelectorAll(".tab")) t.classList.toggle("active", t.dataset.tab === name);
  for (const page of document.querySelectorAll(".tab-page")) page.hidden = page.id !== `tab-${name}`;
}

function uiAction(what) {
  if (what === "toggle-skills") {
    onlyEnabled = !onlyEnabled;
    drawSkills();
  } else if (what === "toggle-room") {
    roomCompact = !roomCompact;
    $("#room").classList.toggle("compact", roomCompact);
    drawRoom();
  } else if (what === "export") exportSave();
  else if (what === "import") $("#import-file").click();
  else if (what.startsWith("delete:")) {
    const slot = Number(what.slice(7));
    if (!confirm(`删除存档位 ${slot}？此操作无法撤销。`)) return;
    storage.clear(slot);
    drawMenu();
  }
  else if (what === "restart") {
    if (!confirm("重新开始会清掉自动存档（手动存档位保留）。确定吗？")) return;
    stack.length = 0;
    drawMenu();
    storage.clear(null);
    game = null;
    showTitle();
  }
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && stack.length) closeMenu();
});

$("#cmd-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = $("#cmd");
  const line = input.value.trim();
  input.value = "";
  if (!line) return;
  if (typed.at(-1) !== line) typed.push(line);
  typedAt = typed.length;
  runCommand(line, true);
});

$("#cmd").addEventListener("keydown", (e) => {
  if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
  e.preventDefault();
  typedAt = Math.max(0, Math.min(typed.length, typedAt + (e.key === "ArrowUp" ? -1 : 1)));
  e.target.value = typed[typedAt] ?? "";
});

$("#toggle-side").addEventListener("click", () => $("#side").classList.add("open"));
$("#close-side").addEventListener("click", () => $("#side").classList.remove("open"));
$("#toggle-cmd")?.addEventListener("click", () => {
  const open = $("#bottom").classList.toggle("show-cmd");
  $("#toggle-cmd").classList.toggle("primary", open);
  if (open) $("#cmd").focus();
  updateRoomMore();
});
$("#room").addEventListener("scroll", updateRoomMore, { passive: true });
$("#room-more")?.addEventListener("click", () => {
  const room = $("#room");
  room.scrollBy({ top: Math.max(120, room.clientHeight * 0.65), behavior: "smooth" });
});
addEventListener("resize", updateRoomMore);
document.addEventListener("visibilitychange", () => { if (document.hidden) autosave(); });
addEventListener("pagehide", autosave);

// ---------- saves as files ----------

function exportSave() {
  const blob = new Blob([JSON.stringify(savedPlayer(game.player), null, 1)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${game.player.name}-${world.name}.save.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

$("#import-file").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  let data;
  try {
    data = JSON.parse(await file.text());
  } catch {
    toast("这不是一个存档文件。");
    return;
  }
  if (!data || typeof data !== "object" || !get(world.rooms, data.room, null) || !data.attrs) {
    toast(`这个存档不属于《${world.name}》。`);
    return;
  }
  const player = playerFromSave(data);
  refresh(world, player);
  stack.length = 0;
  drawMenu();
  startGame(player, [{ text: `已导入存档：${player.name}。`, kind: "gain" }]);
});

// ---------- title screen and starting ----------

let rolled = null;

function drawAttrs() {
  $("#attrs").innerHTML = Object.entries(ATTRS).map(([a, label]) =>
    `<div class="attr"><span>${label}<small>（${ATTR_HINTS[a]}）</small></span><b>${rolled[a]}</b>`
    + `<i style="width:${(rolled[a] - 10) * 8}%"></i></div>`).join("");
}

function showTitle() {
  $("#game").hidden = true;
  $("#title-screen").hidden = false;
  const info = storage.summary(null, world);
  $("#continue-box").hidden = !info;
  $("#continue-info").textContent = info ?? "";
  const slots = [];
  for (let slot = 1; slot <= SAVE_SLOTS; slot++) {
    const s = storage.summary(slot, world);
    if (s) {
      const parts = s.split(" · ");
      const when = parts.length >= 3 ? parts.pop() : "";
      const label = parts.join(" · ");
      slots.push(`<div class="slot-row"><button class="link slot-load" data-slot="${slot}">`
        + `<span class="slot-main"><b>存档位 ${slot}</b> · ${esc(label)}</span>`
        + (when ? `<small class="slot-time">${esc(when)}</small>` : "")
        + `</button><button class="link danger" data-delete-slot="${slot}">删除</button></div>`);
    }
  }
  $("#slots-box").hidden = !slots.length;
  $("#slot-list").innerHTML = slots.join("");
  rolled = rollAttrs(rng);
  drawAttrs();
}

function startGame(player, greeting) {
  game = new Game(world, player, rng, storage);
  lastRoomId = null;
  $("#title-screen").hidden = true;
  $("#game").hidden = false;
  $("#log").innerHTML = "";
  autosave();
  log(greeting);
  drawAll();
  requestAnimationFrame(updateRoomMore);
  focusInput();
}

function resume(data, note) {
  const player = playerFromSave(data);
  refresh(world, player);
  startGame(player, [{ text: note, kind: "gain" }]);
}

$("#continue").addEventListener("click", () => resume(storage.load(null), "欢迎回来！进度会自动保存在这个浏览器里。"));
$("#delete-auto").addEventListener("click", () => {
  if (!confirm("删除自动存档？此操作无法撤销（手动存档位保留）。")) return;
  storage.clear(null);
  showTitle();
});
$("#slot-list").addEventListener("click", (e) => {
  const d = e.target.closest("button")?.dataset ?? {};
  if (d.slot) resume(storage.load(Number(d.slot)), `已读取存档位 ${d.slot}。`);
  else if (d.deleteSlot && confirm(`删除存档位 ${d.deleteSlot}？此操作无法撤销。`)) {
    storage.clear(Number(d.deleteSlot));
    showTitle();
  }
});
$("#reroll").addEventListener("click", () => {
  rolled = rollAttrs(rng);
  drawAttrs();
});

function create() {
  if (storage.load(null) && !confirm("新角色会覆盖自动存档（手动存档位保留）。确定吗？")) return;
  const name = $("#name").value.trim() || "无名氏";
  const intro = world.intro.trim().split("\n\n").map((para) => ({ text: para.split("\n").map((l) => l.trim()).join(""), kind: "info" }));
  startGame(newPlayer(world, name, rolled), [...intro, { text: "进度会自动保存在这个浏览器里。", kind: "dim" }]);
}
$("#start").addEventListener("click", create);
$("#name").addEventListener("keydown", (e) => { if (e.key === "Enter") create(); });

/** Register the shared service worker and precache this game's data and art for offline play. */
function registerOffline(art) {
  if (!("serviceWorker" in navigator)) return;
  const base = location.href;
  const pics = new Set(["cover", ...Object.values(art)]);
  const urls = [
    "./",
    "index.html",
    "world.json",
    "manifest.webmanifest",
    "img/icon-64.png",
    "img/icon-192.png",
    "img/icon-512.png",
    ...[...pics].map((p) => `img/${p}.webp`),
  ].map((u) => new URL(u, base).href);
  navigator.serviceWorker.register("../sw.js", { scope: "../" })
    .then(() => navigator.serviceWorker.ready)
    .then((reg) => (reg.active || navigator.serviceWorker.controller)?.postMessage({ type: "PRECACHE", urls }))
    .catch(() => {});
}

/** Start the game page: `world` names the pack (and its saves), `art` maps areas to pictures. */
export async function boot({ world: id, art = {} }) {
  areaArt = art;
  registerOffline(art);
  try {
    await load(id);
  } catch (e) {
    document.body.innerHTML = `<p class="fatal">载入游戏数据失败：${esc(e.message)}</p>`;
  }
}

async function load(id) {
  const res = await fetch("world.json");
  if (!res.ok) throw new Error(`world.json: ${res.status}`);
  world = makeWorld(await res.json());
  document.title = world.name;
  storage = makeStorage(id);
  showTitle();
}
