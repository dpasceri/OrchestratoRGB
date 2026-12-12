// A slave's fans, standing in its drawn case where that PC's own map
// says each one sits (docs/MULTI_MACHINE.md, "The map"; the map is made on
// the mapper's page).
//
// Nothing here decides where a fan is. The stream's `machines` event carries,
// for every placed device, its middle in the case's own millimetres, the
// place's up, the way its lit face looks, the way out of the case there, where
// each of its rings begins and which way it runs (fan_map.py, stream_machines:
// worked out by the code a look will be drawn from), the owner's word on
// whether it is an intake or an exhaust, and the owner's word on its size. This
// module turns that into one of case-fans.js' fans (createFan) with its lit
// face, its rings and its blades the right way round, and an RX with the side
// plate that reads the right way up toward the glass.
//
// A fan's size, 120, 140 or 200 mm, is said on the mapper's page and kept by the
// viewer for drawing only (the event's `size`; fan_map.py, Sizes): the fan hub
// tells none, and a fan is a 120 until its owner says otherwise. A plain fan
// (kinds.PLAIN: one on a plug of a board's light chip) comes with its size, the
// one its kind says, and is drawn as case-fans.js draws a plain fan of that size
// (FAN_MODELS.FAN), its one ring of lights where the map puts it. A 120 is the
// kind traced from Corsair's pictures (FAN_KINDS); a QX or an LX at 140 is the
// 140 this PC's own page draws for its own fans (createFan: the QX from
// FAN_MODELS' proportions, the LX from the LX140's trace), and at 200 its
// kind's model drawn the same way at that size (FAN_MODELS' proportions: no
// 200 is traced). A size no fan of that kind is drawn at here stays a 120: an
// RX at 140 or 200, since nothing here draws an RX of either.
//
// What that PC shows of the theme comes frame by frame in the stream's
// `machine-lighting` event (fan_map.py, machine_lighting: worked out on this
// PC by the code that PC runs, from the beat alone), and light() paints it. A
// "split" test picture, which the `machines` event carries, stands in its
// place on the fan it is on. A fan is dark when that PC follows no beat.
//
// What is not here, and is not made up: how fast a fan turns, the cooler
// and its screen cap.
import { createFan, paintCaseFan, setFanPower, caseToLayout, rxWordTops, FAN_KINDS, FAN_MODELS, FAN_SIZES } from './case-fans.js';

// The kinds of the map (kinds.py) that are fans, and case-fans.js' name for each: a
// plain fan of each size (kinds.PLAIN) is its plain fan, FAN.
export const SECOND_FAN_KINDS = Object.freeze({qx: 'QX', lx: 'LX', rx: 'RX', fan120: 'FAN', fan140: 'FAN', fan200: 'FAN'});
export const SECOND_FAN_SIZE = 120;

// The size a fan of case-fans.js' `kind` is drawn at, for the `size` the event
// says: that size when createFan has such a fan (a traced kind of that size, or
// a QX or LX at one of FAN_SIZES: 120, 140 or 200), else SECOND_FAN_SIZE.
export function secondFanSize(kind, size) {
  const drawn = Number.isInteger(size) && (Object.hasOwn(FAN_KINDS, `${kind}${size}`)
    || (Object.hasOwn(FAN_MODELS, kind) && FAN_SIZES.includes(size)));
  return drawn ? size : SECOND_FAN_SIZE;
}

const three = v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
// The case's own up, and the side it is looked at through: its glass, +Z
// (case-7000d.js).
const UP = [0, 1, 0], GLASS = [0, 0, 1];

// One device of the `machines` event as a fan to draw, or null for anything
// this module does not draw (the cooler, its cap, a kind it does not know, a
// device whose pose is not whole). A fan's own +Z is its lit face (createFan's
// F), its +Y the place's up, so its +X is to the right of someone looking at
// the lit face: the frame the map's turn is counted in. `airflow` is createFan's:
// 1 when the air leaves through the lit face, -1 when it leaves the other way,
// from the owner's word (an intake blows into the case, against the way out);
// -1, a standard fan seen from its hub's cap, while nothing has been said.
//
// `halfTurn`: an RX's frame turned half round about its axis. Its two side plates
// carry Corsair's word opposite ways up (case-fans.js, rxWordTops: a guess),
// so a fan turned half round keeps its airflow and shows the other
// plate. Real RX fans blowing up and out of a case's top are seen with the
// Corsair word right side up. An RX whose plate
// toward the glass would read upside down is turned; only its frame is: its
// lights, blades and hub stand as the map has them.
export function secondFanPlan(device) {
  const kind = device && Object.hasOwn(SECOND_FAN_KINDS, device.kind) ? SECOND_FAN_KINDS[device.kind] : null;
  if (!kind || typeof device.name !== 'string' || ![device.at, device.up, device.lit, device.out].every(three)) return null;
  const side = cross(device.up, device.lit);
  if (Math.abs(dot(device.up, device.lit)) > 1e-6 || Math.abs(dot(side, side) - 1) > 1e-6) return null;      // not a frame
  const rings = Array.isArray(device.rings) && device.rings.every(r => Array.isArray(r) && Number.isFinite(r[0]) && (r[1] === 1 || r[1] === -1))
    ? device.rings.map(([start, turn]) => ({start, turn})) : undefined;
  const blows = device.air === 'intake' ? device.out.map(n => -n) : device.air === 'exhaust' ? device.out : null;
  const glass = dot(side, GLASS), halfTurn = kind === 'RX' && Math.abs(glass) > .5 && rxWordTops(Math.sign(glass)) * dot(device.lit, UP) < -.5;
  return {id: `second:${device.name}`, name: device.name, kind, size: secondFanSize(kind, device.size), lights: device.lights, rings,
    airflow: blows && dot(blows, device.lit) > 0 ? 1 : -1, halfTurn, at: [...device.at], basis: [side, [...device.up], [...device.lit]]};
}

// The fans of one machine of the event, kept in `parent` (the drawn PC's
// root, whose own millimetres are the case's). set(machine) builds them anew
// only when a fan's kind, size, place or turn changed, paints each with the test
// picture's colours when the event has them and dark when it has none, and
// returns true when anything on the page changed. A fan that cannot be built
// is left out; the rest stand (new hardware must never break the view).
//
// A device of the map that is no fan may have a painter of its own, by its
// kind (`painters`: the cooler's two groups of lights, case-second-lights.js).
// It is handed the device as the event has it and its colours, one [r, g, b]
// a light in the device's own order, or null for dark, at the same moments a
// fan is painted. A painter that fails is said once and never takes the fans
// with it.
//
// The same stands any mapped PC's fans: this PC's own in the main place of the
// page, from the event's `own` (case-second-pc.js, createOwnPC). `called` is
// that PC in words, `device` what a tap on one of its fans opens, and `ids`
// what its fans' own ids begin with.
export function createSecondFans(T, parent, {painters = {}, called = 'The other PC', device: tapped = 'second-pc', ids = 'second'} = {}) {
  const group = new T.Group(); group.name = `${called} · fans`;
  parent.add(group);
  const failed = new Set();
  function other(device, colors) {
    const paint = device && Object.hasOwn(painters, device.kind) ? painters[device.kind] : null;
    if (typeof paint !== 'function') return false;
    try {
      return Boolean(paint(device, colors));
    } catch (error) {
      if (!failed.has(device.kind)) {failed.add(device.kind); console.warn(`${called}'s ${device.kind} lights could not be painted`, error);}
      return false;
    }
  }
  const test = device => Array.isArray(device?.colours) ? device.colours : null;      // a device's test picture, or none
  let built = '[]', painted = '[]', views = new Map();        // as after set() with no device: an empty machine changes nothing
  let listed = [], key = null, lit = false;                   // the last machine's devices and its key; whether a theme's colours are on the fans
  const rest = device => Array.isArray(device?.colours) ? {status: 'ok', colors: device.colours} : null;      // a test picture, or dark
  function clear() {
    for (const view of views.values()) {
      group.remove(view.root);
      view.light.texture.dispose(); view.lights.material.dispose(); view.blades.material.dispose();
    }
    views = new Map();
  }
  function build(plans) {
    clear();
    for (const plan of plans) {
      try {
        const turned = new T.Euler().setFromRotationMatrix(new T.Matrix4().makeBasis(...plan.basis.map(v => new T.Vector3(...v))), 'XYZ');
        const view = createFan(T, {kind: plan.kind, size: plan.size, ledCount: plan.lights, id: `${ids}:${plan.name}`, name: `${called} · ${plan.name}`, rings: plan.rings},
          {position: caseToLayout(plan.at), rotation: [turned.x, turned.y, turned.z].map(T.MathUtils.radToDeg), airflow: plan.airflow});
        view.root.userData.device = tapped;
        if (plan.halfTurn) view.frame.rotation.z = Math.PI;
        setFanPower(view, 1);
        group.add(view.root); views.set(plan.name, view);
      } catch (error) {
        console.warn(`${called}'s ${plan.name} could not be drawn`, error);
      }
    }
  }
  return {
    group,
    get views() {return views;},
    set(machine) {
      const devices = Array.isArray(machine?.devices) ? machine.devices : [];
      const plans = devices.map(secondFanPlan).filter(Boolean);
      // What is painted: each device's test picture, and for one that is no fan what its painter places its lights by.
      const fans = new Set(plans.map(plan => plan.name));
      const shape = JSON.stringify(plans), colours = JSON.stringify(devices.map(d => [d?.name, d?.colours ?? null,
        fans.has(d?.name) ? null : [d?.kind, d?.lights, d?.rings, d?.up, d?.lit]]));
      // The devices a frame of colours runs over, in the event's order, with the key such a frame must carry.
      listed = devices.every(d => typeof d?.name === 'string' && Number.isInteger(d.lights) && d.lights >= 0) ? devices : [];
      key = typeof machine?.key === 'string' ? machine.key : null;
      if (shape === built && colours === painted) return false;
      if (shape !== built) {built = shape; build(plans);}
      painted = colours; lit = false;
      for (const device of devices) {
        const view = views.get(device?.name);
        if (view) paintCaseFan(T, view, rest(device)); else other(device, test(device));
      }
      return true;
    },
    // What that PC shows of the theme at this moment: `rgb` holds three bytes a
    // light for every device of the machine set() was last given, in its order
    // (a Uint8Array), and `frameKey` says which devices it was made for. Each
    // drawn fan without a test picture on it is painted; a frame made for other
    // devices paints nothing. null in place of `rgb`: that PC shows no theme
    // now, and the fans go back to dark (or their test picture). Returns true
    // when anything on the page changed.
    light(frameKey, rgb) {
      if (!rgb) {
        if (!lit) return false;
        lit = false;
        for (const device of listed) {const view = views.get(device.name); if (view) paintCaseFan(T, view, rest(device)); else other(device, test(device));}
        return true;
      }
      const total = listed.reduce((sum, device) => sum + device.lights, 0);
      if (key === null || frameKey !== key || rgb.length !== 3 * total) return false;
      let at = 0, changed = false;
      for (const device of listed) {
        const view = views.get(device.name);
        if (!Array.isArray(device.colours) && (view || Object.hasOwn(painters, device.kind))) {
          const colors = Array.from({length: device.lights}, (_, i) => [rgb[at + 3 * i], rgb[at + 3 * i + 1], rgb[at + 3 * i + 2]]);
          changed = (view ? paintCaseFan(T, view, {status: 'ok', colors}) : other(device, colors)) || changed;
        }
        at += 3 * device.lights;
      }
      lit = lit || changed;
      return changed;
    },
  };
}
