// Replay traces recorded from the Python engine (tests/webdiff.py) on the JS engine and
// report the first step where the two disagree.
//
//   node web/test/replay.mjs --data web/data trace.json [more.json ...]

import { readFileSync } from "node:fs";
import { Game, playerFromSave, savedPlayer } from "../js/engine/game.js";
import { makeWorld } from "../js/engine/model.js";
import { Rng } from "../js/engine/py.js";

/** Everything the Python side records about the game after a step (keep in step with webdiff.py). */
export function snapshot(g) {
  return {
    player: g.player,
    fighting: g.fighting, held: g.held, training: g.training,
    choice: g.choice ? [g.choice[0], g.choice[1], g.choice[2].map((r) => r.label)] : null,
    progress: g.progress, last_room: g.last_room, med_gain: g.med_gain, med_idle: g.med_idle,
    ground: Object.fromEntries(Object.entries(g.ground).filter(([, v]) => Object.keys(v).length)),
    mobs: Object.fromEntries(Object.entries(g.mobs).map(([iid, m]) =>
      [iid, [m.alive, m.hp, m.neili, m.room, m.respawn_in, m.effects, m.cooldowns, m.stun, m.revived]])),
  };
}

/** JSON with sorted keys, so two states compare equal whatever order their keys were set in. */
function canon(v) {
  if (Array.isArray(v)) return `[${v.map(canon).join(",")}]`;
  if (v && typeof v === "object") return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${canon(v[k])}`).join(",")}}`;
  return JSON.stringify(v);
}

function firstDiff(a, b, path = "") {
  if (canon(a) === canon(b)) return null;
  if (a && b && typeof a === "object" && typeof b === "object") {
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
      const d = firstDiff(a[k], b[k], `${path}.${k}`);
      if (d) return d;
    }
  }
  return `${path}: python ${canon(a)} / js ${canon(b)}`;
}

function memoryStore() {
  const slots = {};
  return {
    save: (player, slot) => { slots[slot ?? "auto"] = JSON.stringify(savedPlayer(player)); },
    load: (slot) => (slots[slot] ? JSON.parse(slots[slot]) : null),
  };
}

const worlds = {};

export function replay(trace, dataDir) {
  const world = worlds[trace.world] ??= makeWorld(JSON.parse(readFileSync(`${dataDir}/${trace.world}.json`, "utf8")));
  const g = new Game(world, playerFromSave(trace.player), new Rng(trace.seed), memoryStore());
  const snaps = trace.snapshots;
  if (snaps["-1"]) {
    const d = firstDiff(snaps["-1"], JSON.parse(JSON.stringify(snapshot(g))));
    if (d) return `at start: ${d}`;
  }
  for (const [i, [kind, line, want]] of trace.steps.entries()) {
    const got = (kind === "do" ? g.do(line) : g.tick()).map((m) => [m.text, m.kind]);
    if (canon(got) !== canon(want)) {
      const recent = trace.steps.slice(Math.max(0, i - 5), i).map(([k, l]) => (k === "do" ? `› ${l}` : "tick"));
      const show = (out) => out.map(([t, k]) => `    [${k}] ${t}`).join("\n");
      return `step ${i} (${kind === "do" ? `› ${line}` : "tick"}) after ${recent.join(" | ")}\n`
        + `  python:\n${show(want)}\n  js:\n${show(got)}`;
    }
    if (snaps[i]) {
      const d = firstDiff(snaps[i], JSON.parse(JSON.stringify(snapshot(g))));
      if (d) return `step ${i} (${kind === "do" ? `› ${line}` : "tick"}) state differs: ${d}`;
    }
  }
  return null;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  let dataDir = new URL("../data", import.meta.url).pathname;
  if (args[0] === "--data") [, dataDir] = args.splice(0, 2);
  let failed = 0;
  for (const file of args) {
    const trace = JSON.parse(readFileSync(file, "utf8"));
    const problem = replay(trace, dataDir);
    console.log(problem ? `FAIL ${trace.name}: ${problem}` : `ok   ${trace.name} (${trace.steps.length} steps)`);
    if (problem) failed += 1;
  }
  process.exit(failed ? 1 : 0);
}
