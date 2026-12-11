// A slave's cooler and graphics card, lit in the picture: the cooler's
// 20 lights round its head and 24 round its screen, as that PC's own map has
// them, and the card's five lit parts, each one colour.
//
// Nothing here decides a colour or where a light is. The colours are the
// device's own, light by light, as the stream's `machine-lighting` event
// carries them (or a test picture, from `machines`); case-second-fans.js
// hands them over, since it is the one place that knows how such a frame is
// cut up. Where each light is round the head comes from the device's entry in
// the map: its ring's first light, in degrees clockwise from the place's up
// seen from the lit face, and which way the ring runs (fan_map.py,
// stream_machines: `rings`, `up`, `lit`).
//
// The drawn cooler (case-titan.js) has a lit mesh for each group of lights,
// with u running once round the head. A light becomes a soft patch of its
// colour on that mesh at its place round the head, in a strip of texels the
// mesh shows as its own glow. The cap's frosted top is left dark: which
// lights light it is not known. The screen is not this file's:
// case-second-screen.js shows that PC's frame on it.

// How bright a lit part glows at a full colour, and how many texels a strip has.
export const COOLER_GLOW = 2.6;
export const COOLER_TEXELS = 256;
// The kinds of the map (kinds.py) that are the cooler's two groups of lights,
// and case-titan.js' name for each (TITAN_LIGHTS' `group`).
export const COOLER_GROUPS = Object.freeze({titan: 'cooler', cap: 'cap'});

const three = v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

// Where each light of a device's ring is, as a way out from the ring's middle
// in the case's own frame: `up` at the ring's first-light angle of 0, turning
// clockwise for someone looking at the lit face. null when the entry is not
// whole.
export function lightDirections(device) {
  const ring = Array.isArray(device?.rings) && device.rings.length === 1 ? device.rings[0] : null;
  if (!ring || !Number.isFinite(ring[0]) || (ring[1] !== 1 && ring[1] !== -1) || !three(device.up) || !three(device.lit)
    || !Number.isInteger(device.lights) || device.lights < 1) return null;
  const side = cross(device.up, device.lit);                   // to the right of someone looking at the lit face
  return Array.from({length: device.lights}, (_, i) => {
    const turn = (ring[0] + ring[1] * 360 * i / device.lights) * Math.PI / 180;
    return device.up.map((n, k) => n * Math.cos(turn) + side[k] * Math.sin(turn));
  });
}

// The strip for one lit mesh: `colors` one [r, g, b] a light, `places` each
// light's u (0 to 1 round the head). Every texel is the sum of the lights
// near it, each fading over about its own share of the ring. A sum past full
// is the whole colour scaled back, never each of its three parts cut off by
// itself: cut off so, a gold (255, 180, 36) under two neighbours comes out
// lime.
export function fillCoolerStrip(data, colors, places) {
  const texels = data.length / 4, reach = .6 / Math.max(1, places.length);
  for (let x = 0; x < texels; x++) {
    const u = (x + .5) / texels;
    let r = 0, g = 0, b = 0;
    for (let i = 0; i < places.length; i++) {
      const apart = Math.abs(u - places[i]), d = Math.min(apart, 1 - apart) / reach;
      if (d > 3) continue;
      const share = Math.exp(-.5 * d * d);
      r += colors[i][0] * share; g += colors[i][1] * share; b += colors[i][2] * share;
    }
    const top = Math.max(r, g, b);
    if (top > 255) {                    // past full: the whole colour scaled back, keeping its hue
      const k = 255 / top;
      r = Math.round(r * k); g = Math.round(g * k); b = Math.round(b * k);
    }
    data[4 * x] = r; data[4 * x + 1] = g; data[4 * x + 2] = b; data[4 * x + 3] = 255;
  }
}

// The painters for a drawn cooler (createSecondCooler's `pump`), by the map's
// kind: {titan, cap}, each (device, colors) => whether the picture changed.
// `colors` is one [r, g, b] for each of the device's lights in its own order,
// or null for dark. `frame` is the object whose own frame is the case's
// millimetres (the drawn PC's root). A device whose count or entry does not
// fit the drawn part leaves it dark. A cooler that could not be drawn gives
// no painters, and the page stands.
export function createCoolerPainters(T, pump, frame) {
  const painters = {};
  if (!pump || !Array.isArray(pump.lights) || !frame) return painters;
  const toHead = new T.Matrix4(), turned = new T.Quaternion(), way = new T.Vector3();
  for (const [kind, group] of Object.entries(COOLER_GROUPS)) {
    const light = pump.lights.find(one => one?.group === group && one.mesh?.isMesh);
    if (!light) continue;
    const data = new Uint8Array(4 * COOLER_TEXELS).fill(0);
    for (let x = 3; x < data.length; x += 4) data[x] = 255;
    const strip = new T.DataTexture(data, COOLER_TEXELS, 1, T.RGBAFormat);
    strip.colorSpace = T.SRGBColorSpace; strip.wrapS = T.RepeatWrapping; strip.magFilter = strip.minFilter = T.LinearFilter;
    strip.needsUpdate = true;
    const material = light.mesh.material;
    material.emissiveMap = strip; material.emissive.setRGB(1, 1, 1); material.emissiveIntensity = COOLER_GLOW; material.needsUpdate = true;
    let shown = 'dark';
    painters[kind] = (device, colors) => {
      const ways = Array.isArray(colors) && colors.length === light.count && device?.lights === light.count ? lightDirections(device) : null;
      const key = ways ? JSON.stringify([colors, device.rings, device.up, device.lit]) : 'dark';
      if (key === shown) return false;
      shown = key;
      if (!ways) {
        for (let x = 0; x < data.length; x += 4) data[x] = data[x + 1] = data[x + 2] = 0;
      } else {
        // Each light's way out, turned into the head's own frame: its u is its angle round the head's
        // +Y, anticlockwise seen from above from +X (case-titan.js, the lit meshes' u).
        frame.updateWorldMatrix(true, false); light.mesh.updateWorldMatrix(true, false);
        toHead.copy(frame.matrixWorld).invert().multiply(light.mesh.matrixWorld).decompose(way, turned, new T.Vector3());
        turned.invert();
        const places = ways.map(out => {
          way.fromArray(out).applyQuaternion(turned);
          return ((Math.atan2(-way.z, way.x) / (2 * Math.PI)) % 1 + 1) % 1;
        });
        fillCoolerStrip(data, colors, places);
      }
      strip.needsUpdate = true;
      return true;
    };
  }
  return painters;
}

// How bright a lit part of the graphics card glows at a full colour, and how
// much of that the clear fin beside its far fan catches.
export const CARD_GLOW = 2.4;
export const CARD_CATCH = .35;

// The painter for a drawn graphics card (createSecondCard's return), by the
// map's kind: {aorus: (device, colors) => whether the picture changed}. The
// card's lights are not a row: each lit part holds one colour (cardlights.py,
// PARTS), and the drawn card names its lit meshes by those parts, in their
// order (`lights`: [{part: 1..5, mesh, catches}]). `colors` is one [r, g, b]
// a part, or null for dark. What a part's light is said to catch (the clear
// fin, seen by eye on a real one) glows weaker in the same colour. A count that does
// not fit leaves the card dark; a card that could not be drawn gives no
// painter.
export function createCardPainters(T, card) {
  const parts = Array.isArray(card?.lights) ? card.lights.filter(light => Number.isInteger(light?.part) && light.part >= 1 && light.mesh?.isMesh) : [];
  if (!parts.length) return {};
  // A lit part is seen from whichever side the eye is on: a fan's ring is the inner face of its rim, a thin cone that
  // faces away from someone looking straight at the fan, and drawn one-sided it would never show its colour.
  for (const light of parts) light.mesh.material.side = T.DoubleSide;
  const glow = (mesh, colour, share) => {
    mesh.material.emissive.setRGB(colour[0] / 255, colour[1] / 255, colour[2] / 255, T.SRGBColorSpace);
    mesh.material.emissiveIntensity = CARD_GLOW * share;
  };
  let shown = 'dark';
  return {aorus: (device, colors) => {
    const fits = Array.isArray(colors) && colors.length === device?.lights && parts.every(light => light.part <= colors.length)
      && colors.every(colour => Array.isArray(colour) && colour.length === 3 && colour.every(n => Number.isInteger(n) && n >= 0 && n <= 255));
    const key = fits ? JSON.stringify(colors) : 'dark';
    if (key === shown) return false;
    shown = key;
    for (const light of parts) {
      const colour = fits ? colors[light.part - 1] : [0, 0, 0];
      glow(light.mesh, colour, 1);
      for (const caught of Array.isArray(light.catches) ? light.catches : []) if (caught?.mesh?.isMesh) glow(caught.mesh, colour, CARD_CATCH);
    }
    return true;
  }};
}
