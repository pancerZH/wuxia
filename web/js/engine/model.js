// World data (exported from the TOML packs by tools/build_web.py) and runtime state.
// A port of wuxia/engine/model.py: field names stay as in Python, so saves are shared.

export const DIRECTIONS = {
  north: "北", south: "南", east: "东", west: "西",
  northeast: "东北", northwest: "西北", southeast: "东南", southwest: "西南",
  up: "上", down: "下", enter: "里", out: "外",
};

export const ATTRS = { str: "膂力", con: "根骨", dex: "身法", int: "悟性" };
const CMP_OPS = [">=", "<=", "==", "!=", ">", "<"];

/** 'attr:int>=20' -> ['attr:int', '>=', '20'], or [expr, '', ''] if plain. */
export function splitCmp(expr) {
  for (const op of CMP_OPS) {
    const i = expr.indexOf(op);
    if (i >= 0) return [expr.slice(0, i).trim(), op, expr.slice(i + op.length).trim()];
  }
  return [expr, "", ""];
}

/** Own-key lookups, so a typed word like "constructor" never finds Object.prototype. */
export const has = (obj, key) => Object.hasOwn(obj, key);
export const get = (obj, key, dflt) => (Object.hasOwn(obj, key) ? obj[key] : dflt);

/** Python's str.partition. */
export function partition(s, sep) {
  const i = s.indexOf(sep);
  return i < 0 ? [s, "", ""] : [s.slice(0, i), sep, s.slice(i + sep.length)];
}

export const selfOnly = (pf) => Boolean(
  pf.heal || pf.heal_pct || pf.neili_pct || pf.cleanse
  || (pf.apply?.length && pf.apply.every((a) => a.on_self) && pf.hits === 1 && pf.mult === 1 && !pf.stun && !pf.scale_effect)
);

/** Prepare a world exported as JSON: the derived table of basic skills. */
export function makeWorld(data) {
  const basics = {};
  for (const s of Object.values(data.skills)) {
    if (s.basic) for (const t of s.types) basics[t] = s.id;
  }
  return { ...data, basics };
}

export function newActor(fields) {
  return {
    neili: 0, max_neili: 0, skills: {}, enabled: {}, weapon: "", armor: "",
    cooldowns: {}, stun: 0, effects: {}, revived: false, ...fields,
  };
}

/** A Player with every field of the Python dataclass, filled from `fields`. */
export function newPlayerState(fields) {
  return newActor({
    jing: 0, max_jing: 0, exp: 0, pot: 0, money: 0, inventory: {}, points: {},
    sect: "", master: "", meditating: false, obtained: [], flags: [], vars: {}, traits: {}, bought: {}, visited: [], played: 0,
    ...fields,
  });
}

export const PLAYER_FIELDS = Object.keys(newPlayerState({ name: "", attrs: {}, hp: 0, max_hp: 0, room: "" }));
