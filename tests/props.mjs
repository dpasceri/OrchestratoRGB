// Property checks for the page's code: one rule tried on many made-up inputs.
// The same idea and the same names as tests/props.py, for node:test:
//
//   import test from 'node:test';
//   import { forall, lists, colours } from './props.mjs';
//
//   test('a frame decodes to what was encoded', () => {
//     forall([lists(colours(), { max: 200 })], (leds) => {
//       assert.deepEqual(decode(encode(leds)), leds);
//     });
//   });
//
// Every run is the same run: each property draws from a seed made from its own
// name (the `name` option, else the test's text), so a failure is never a flaky
// one. It throws with the seed, the try and the input; PROPS_SEED=<seed> makes it
// again, PROPS_RUNS asks for more tries (a whole number from 1: one below that is
// refused, for it would pass every property untried), PROPS_SEED=random for a fresh
// seed.

const RUNS = 200;

function crc32(text) {
  let c, crc = 0xffffffff;
  for (let n = 0; n < text.length; n++) {
    c = (crc ^ text.charCodeAt(n)) & 0xff;
    for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1;
    crc = (crc >>> 8) ^ c;
  }
  return (crc ^ 0xffffffff) >>> 0;
}

// mulberry32: small, fast and the same on every machine
export function random(seed) {
  let a = seed >>> 0;
  const next = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return {
    next,
    int: (lo, hi) => lo + Math.floor(next() * (hi - lo + 1)),
    pick: (list) => list[Math.floor(next() * list.length)],
  };
}

export function gen(draw, edges = []) {
  const g = (rnd) => (edges.length && rnd.next() < 0.2 ? rnd.pick(edges) : draw(rnd));
  g.map = (fn) => gen((rnd) => fn(g(rnd)), edges.map(fn));
  return g;
}

export const just = (value) => gen(() => value);
export const sampled = (choices) => gen((rnd) => rnd.pick(choices), [choices[0], choices[choices.length - 1]]);
export const oneOf = (...gens) => gen((rnd) => rnd.pick(gens)(rnd));
export const booleans = () => gen((rnd) => rnd.next() < 0.5, [false, true]);

export function ints(lo = -(2 ** 31), hi = 2 ** 31 - 1) {
  const clamp = (v) => Math.min(Math.max(v, lo), hi);
  const edges = [...new Set([lo, hi, clamp(0), clamp(1), clamp(-1), clamp(lo + 1), clamp(hi - 1)])];
  return gen((rnd) => rnd.int(lo, hi), edges);
}

export function floats(lo = -1e6, hi = 1e6, { nan = false, inf = false } = {}) {
  const edges = [lo, hi, Math.min(Math.max(0, lo), hi), (lo + hi) / 2];
  if (nan) edges.push(NaN);
  if (inf) edges.push(Infinity, -Infinity);
  return gen((rnd) => {
    if (rnd.next() < 0.3) return Math.min(Math.max((rnd.next() * 2 - 1) * 10 ** -rnd.int(0, 9), lo), hi);
    return lo + rnd.next() * (hi - lo);
  }, edges);
}

export function text({ alphabet = 'abcxyzABC019 -_./:', min = 0, max = 40 } = {}) {
  return gen((rnd) => {
    let out = '';
    for (let n = rnd.int(min, max); n > 0; n--) out += alphabet[rnd.int(0, alphabet.length - 1)];
    return out;
  }, [alphabet[0].repeat(min)]);
}

export function lists(g, { min = 0, max = 30 } = {}) {
  return gen((rnd) => {
    const n = rnd.pick([min, max, rnd.int(min, max)]);
    if (n && rnd.next() < 0.15) {
      const one = g(rnd);
      return Array.from({ length: n }, () => one);
    }
    return Array.from({ length: n }, () => g(rnd));
  });
}

export const tuples = (...gens) => gen((rnd) => gens.map((g) => g(rnd)));

export function colours() {
  const channel = ints(0, 255);
  return gen((rnd) => [channel(rnd), channel(rnd), channel(rnd)],
    [[0, 0, 0], [255, 255, 255], [255, 0, 0], [0, 255, 0], [0, 0, 255], [1, 1, 1], [254, 254, 254]]);
}

const YEAR = 365.25 * 86400;

// A show time in seconds (beat.py: since 2026-01-01), as tests/props.py draws it: the
// start, the first minutes, days of running, late in its first year (2.77e7, about 320
// days) and the ten years after it, and the spots where a whole number of seconds or a
// large float lose their fine steps.
export function times() {
  return gen((rnd) => rnd.pick([rnd.next() * 60, rnd.next() * 86400 * 30, rnd.next() * 11 * YEAR,
    rnd.int(0, 1e6) + rnd.pick([0, 1e-9, 0.5, 1 - 1e-9])]),
  [0, 1e-9, 1 / 95, 0.5, 1, 59.999, 3600, 86400, 2 ** 31 / 1000, 1e7,
    2.77e7, YEAR, 2 * YEAR + 0.5, 10 * YEAR, 11 * YEAR - 1e-6]);
}

function seedFor(name) {
  const wanted = process.env.PROPS_SEED;
  if (wanted === 'random') return Math.floor(Math.random() * 2 ** 32);
  if (wanted) return Number(wanted) >>> 0;
  return crc32(name);
}

// How many tries: PROPS_RUNS when it is set, else the property's own number, else RUNS.
// Fewer than one is refused, never a pass with nothing tried (PROPS_RUNS=0 would
// pass a false property, and so would a negative one).
function runsFor(own) {
  const wanted = process.env.PROPS_RUNS;
  const count = wanted ? Number(wanted) : own || RUNS;
  if (!Number.isInteger(count) || count < 1) {
    const said = wanted ? `PROPS_RUNS is ${JSON.stringify(wanted)}` : `its runs are ${JSON.stringify(own)}`;
    throw new Error(`props: ${said}: a property is tried a whole number of times, 1 or more, or it would pass untried`);
  }
  return count;
}

export function forall(gens, check, { runs, name } = {}) {
  const label = name ?? check.toString().slice(0, 200);
  const seed = seedFor(label);
  const count = runsFor(runs);
  for (let k = 0; k < count; k++) {
    const rnd = random((seed * 1000003 + k) >>> 0);
    const values = gens.map((g) => g(rnd));
    try {
      check(...values);
    } catch (error) {
      let shown = JSON.stringify(values);
      if (shown && shown.length > 1500) shown = shown.slice(0, 1500) + ' ...';
      error.message += `\n  property broke on try ${k} of ${count}\n  input: ${shown}\n  again with: PROPS_SEED=${seed}`;
      throw error;
    }
  }
}
