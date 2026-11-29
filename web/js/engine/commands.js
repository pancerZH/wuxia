// Command registry and parser (port of wuxia/engine/commands.py).
// Handlers live in game.js, skills.js and combat.js.

import { DIRECTIONS, has } from "./model.js";

export const COMMANDS = {};   // canonical verb -> handler(game, args)
export const ALIASES = {};    // any spelling -> canonical verb
export const PASSIVE = new Set();  // verbs that do not interrupt meditation
export const HELP = [];       // [spellings, description] for the help command

export const DIR_ALIASES = {
  ...Object.fromEntries(Object.keys(DIRECTIONS).map((d) => [d, d])),
  ...Object.fromEntries(Object.entries(DIRECTIONS).map(([d, label]) => [label, d])),
  n: "north", s: "south", e: "east", w: "west", u: "up", d: "down",
  ne: "northeast", nw: "northwest", se: "southeast", sw: "southwest",
  进: "enter", 出: "out",
};

export function command(names, fn, { help = "", passive = false } = {}) {
  const verb = names[0];
  COMMANDS[verb] = fn;
  for (const n of names) ALIASES[n] = verb;
  if (passive) PASSIVE.add(verb);
  if (help) HELP.push([names.join(" / "), help]);
  return fn;
}

const isAscii = (s) => /^[\x00-\x7f]*$/.test(s);

/** Python's str.isdigit, for the digits a player can type (half or full width). */
export const isDigit = (s) => /^[0-9０-９]+$/.test(s);
export const toInt = (s) => parseInt(s.replace(/[０-９]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0)), 10);

/** Python's str.split(): split on runs of whitespace, no empty words. */
export const words = (line) => line.split(/\s+/).filter(Boolean);

export function parse(line) {
  const ws = words(line);
  if (!ws.length) return [null, []];
  const [head, ...args] = ws;
  const low = head.toLowerCase();
  if (has(DIR_ALIASES, low) && !args.length) return ["go", [DIR_ALIASES[low]]];
  if (has(ALIASES, low)) return [ALIASES[low], args];
  // Chinese verbs may be typed without a space: "学基本剑法" -> "学" + "基本剑法".
  const byLength = Object.keys(ALIASES).sort((a, b) => b.length - a.length);
  for (const alias of byLength) {
    if (!isAscii(alias) && head.startsWith(alias)) return [ALIASES[alias], [head.slice(alias.length), ...args]];
  }
  return [null, args];
}

/** Split a trailing repeat count off the arguments: ["铁剑", "3"] -> [3, ["铁剑"]]. */
export function splitCount(args, limit = 50) {
  if (args.length > 1 && isDigit(args.at(-1))) {
    return [Math.max(1, Math.min(limit, toInt(args.at(-1)))), args.slice(0, -1)];
  }
  return [1, args];
}
