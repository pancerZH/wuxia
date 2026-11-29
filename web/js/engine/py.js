// The few Python semantics the engine relies on, so the port behaves the same.

/** Python's a // b for integers. */
export const div = (a, b) => Math.floor(a / b);

/** Python's max(items, key=...): the first item with the largest key. */
export function maxBy(items, key) {
  let best = items[0], bestKey = key(best);
  for (const x of items.slice(1)) {
    const k = key(x);
    if (k > bestKey) [best, bestKey] = [x, k];
  }
  return best;
}

/** dict.fromkeys(values): the distinct values in their first order. */
export const unique = (values) => [...new Set(values)];

/**
 * Python 3.12's sum() of ints and floats: ints add exactly until the first float, after that
 * floats add with Neumaier compensation (and ints plainly). Bit-for-bit the same totals, so
 * combat rolls agree with the Python engine. Whole numbers here are always ints in the data.
 */
export function pysum(values) {
  let k = 0, total = 0;
  for (; k < values.length && Number.isInteger(values[k]); k++) total += values[k];
  if (k === values.length) return total;
  let f = total + values[k], c = 0;
  for (k++; k < values.length; k++) {
    const x = values[k];
    if (Number.isInteger(x)) {
      f += x;
      continue;
    }
    const t = f + x;
    c += Math.abs(f) >= Math.abs(x) ? (f - t) + x : (x - t) + f;
    f = t;
  }
  return c && Number.isFinite(c) ? f + c : f;
}

/** A small seedable generator (mulberry32) with the three calls the engine makes. */
export class Rng {
  constructor(seed = (Math.random() * 2 ** 32) >>> 0) {
    this.state = seed >>> 0;
  }

  random() {
    this.state = (this.state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(this.state ^ (this.state >>> 15), this.state | 1);
    t = (t + Math.imul(t ^ (t >>> 7), t | 61)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  randint(a, b) {
    return a + Math.floor(this.random() * (b - a + 1));
  }

  choice(items) {
    return items[Math.floor(this.random() * items.length)];
  }
}
