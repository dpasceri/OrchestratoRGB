/**
 * The picture on the drawn monitor's glass (case-monitor.js).
 *
 * The page never sees the real screen. It is told two things the RGB app
 * already knows (the stream's `screen` event): whether the monitor is lit and
 * whether the screen saver is playing, with the theme it plays. From that the
 * glass is black (asleep), a soft plain glow (lit, whatever is on it) or a
 * basic copy of the theme's screen saver, painted here in the page.
 *
 * A copy is one small stateless picture: a GLSL function of a point and the
 * time, in its own module (case-screen-ember.js, case-screen-beads.js,
 * case-screen-firefly.js), drawn into a 384 × 162 texture at most 30 times a
 * second, only while it shows and only while the glass is in view (15 times a
 * second on a device that is missing frames). The real scenes are simulations
 * on the PC's graphics card; these are the same pictures at very low settings,
 * so a phone is never loaded by them.
 *
 * A theme module exports
 *
 *   export const SCENE = {
 *     name: 'ember',
 *     glsl: `...`,            // GLSL ES 3.00; defines  vec3 scene(vec2 uv)
 *     uniforms(T) {...},      // optional: {uName: {value}} built once (small data textures)
 *   };
 *
 * The project's themes have theirs in this folder. A theme of a PC's own brings its copy in
 * its own folder (monitor_copy.js: fan_map.py serves it, case-view.js loads it), and the
 * glass takes it when it has loaded (`add`); its name is the theme's, whatever it says.
 *
 * `scene(uv)` gives the light at a point of the picture, uv from the bottom
 * left corner (0..1), in the real scenes' own measure: linear light, sRGB
 * primaries, 1.0 the desktop's white, highlights up to about 3. It may read
 *   uniform float uTime;     seconds since this picture began to show
 *   uniform vec2  uRes;      the picture's size in pixels
 *   uniform float uAspect;   its width over its height (2.370)
 * which are declared for it. Measure in picture heights, never pixels:
 *   vec2 p = (uv - 0.5) * vec2(uAspect, 1.0);
 * No DOM, network or hardware access.
 */
export const SCREEN_SIZE = Object.freeze([384, 162]);
export const SCREEN_ASPECT = 5120 / 2160;
// Pictures a second while a copy plays (a still picture is drawn once), and on
// a device that is missing frames.
export const SCREEN_HZ = 30, SCREEN_SLOW_HZ = 15;
// The screen saver's own fades (show.py): up from black at the start, to
// black and up again when the theme changes.
export const FADES = Object.freeze({first: 1.0, rise: 1.6, dim: 0.5});
// The scene shown when the lights are on a theme with no screen saver (show.py STANDING).
export const STANDING = 'beads';

const VERTEX = 'in vec3 position; in vec2 uv; out vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const HEAD = `precision highp float; precision highp int; precision highp sampler2D;
uniform float uTime, uFade, uAspect; uniform vec2 uRes;
in vec2 vUv; out vec4 outColor;
`;
// The screen saver's SDR preview (glsl/post/encode.frag, mode 1): highlights
// roll off toward white with their colour kept; then one code value of noise,
// so the dark gradients do not step.
const TAIL = `
vec3 screenToSrgb(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c)); }
vec3 screenToLinear(vec3 c) { return mix(c / 12.92, pow((c + .055) / 1.055, vec3(2.4)), step(.04045, c)); }
void main() {
  vec3 c = max(scene(vUv), 0.) * uFade;
  float peak = max(c.r, max(c.g, c.b));
  if (peak > 0.) c *= (1. + peak / 9.) / (1. + peak);
  float n = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5;
  outColor = vec4(screenToLinear(clamp(screenToSrgb(min(c, 1.)) + n / 255., 0., 1.)), 1.);
}`;
// The whole fragment shader round a theme's `scene`.
export const sceneShader = glsl => HEAD + glsl + TAIL;

// A lit monitor with nothing of ours on it: a soft plain glow, a little
// brighter toward the middle. It says "on" and shows nothing.
export const GLOW = Object.freeze({name: 'glow', glsl: `
vec3 scene(vec2 uv) {
  vec2 p = (uv - .5) * vec2(uAspect, 1.);
  float d = dot(p, p);
  return vec3(.034, .042, .058) * (1. - .55 * smoothstep(0., 1.5, d)) * (.92 + .08 * uv.y);
}`});

/**
 * What the glass shows for a `screen` reading: 'off' (asleep, or not known),
 * 'glow' (lit) or a theme's name (the screen saver is playing it). `names`
 * are the themes that have a copy here. The viewer names only a scene the screen
 * saver has (display_link.saver_scene), so a theme named that has no copy here
 * is one the real screen shows: the glass glows for it, and never shows another
 * theme's picture in its place. With no scene named, it shows the one the screen
 * saver stands on (STANDING).
 */
export function screenShows(reading, names) {
  if (!reading || reading.lit !== true) return 'off';
  if (reading.saver !== true) return 'glow';
  if (typeof reading.scene === 'string' && reading.scene) return names.includes(reading.scene) ? reading.scene : 'glow';
  return names.includes(STANDING) ? STANDING : 'glow';
}

// Why a fragment shader does not compile on `renderer`'s context, in its own words; '' when it
// does, or when it cannot be tried there (a renderer with no context of its own, as a test's,
// or a context that is lost: the page then waits for it, and draws nothing meanwhile).
function compileFault(renderer, source) {
  const gl = renderer.getContext?.();
  if (!gl?.createShader || gl.isContextLost?.()) return '';
  const shader = gl.createShader(gl.FRAGMENT_SHADER);
  if (!shader) return '';
  gl.shaderSource(shader, '#version 300 es\n' + source); gl.compileShader(shader);
  const fault = gl.getShaderParameter(shader, gl.COMPILE_STATUS) ? '' : (gl.getShaderInfoLog(shader) || 'it does not compile').trim();
  gl.deleteShader(shader);
  return fault;
}

/**
 * The glass's picture: `texture` (sRGB) for the screen's material.
 * `set(reading)` takes the stream's `screen` reading; `update(now, seen)` (ms)
 * draws the picture when one is due and returns whether it drew. While the
 * glass is out of view (`seen` false) nothing is drawn and a change happens
 * at once, without a fade nobody would see. `rate` is the pictures a second.
 * `scenes` are the theme modules' SCENE objects.
 */
export function createScreen(T, renderer, scenes = []) {
  const [width, height] = SCREEN_SIZE;
  const target = new T.WebGLRenderTarget(width, height, {depthBuffer: false, colorSpace: T.SRGBColorSpace,
    minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, generateMipmaps: true});
  target.texture.name = 'Monitor picture';
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2)), stage = new T.Scene(), camera = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  quad.frustumCulled = false; stage.add(quad);
  const materials = new Map();
  const material = scene => {
    const uniforms = {uTime: {value: 0}, uFade: {value: 1}, uAspect: {value: SCREEN_ASPECT}, uRes: {value: new T.Vector2(width, height)}, ...(scene.uniforms?.(T) ?? {})};
    return new T.RawShaderMaterial({name: `Monitor picture · ${scene.name}`, glslVersion: T.GLSL3, vertexShader: VERTEX,
      fragmentShader: sceneShader(scene.glsl), uniforms, depthTest: false, depthWrite: false});
  };
  for (const scene of [GLOW, ...scenes]) materials.set(scene.name, material(scene));
  const names = scenes.map(scene => scene.name), black = new T.Color(0x000000), previous = new T.Color();
  function clear() {
    const last = renderer.getRenderTarget(), alpha = renderer.getClearAlpha(); renderer.getClearColor(previous);
    renderer.setRenderTarget(target); renderer.setClearColor(black, 1); renderer.clear(true, false, false);
    renderer.setClearColor(previous, alpha); renderer.setRenderTarget(last);
  }
  // One picture of `name` at `time` seconds, `fade` 0 black to 1.
  function draw(name, time, fade = 1) {
    const material = materials.get(name);
    if (!material || fade <= 0) {clear(); return;}
    material.uniforms.uTime.value = time; material.uniforms.uFade.value = fade;
    const last = renderer.getRenderTarget();
    quad.material = material; renderer.setRenderTarget(target); renderer.render(stage, camera); renderer.setRenderTarget(last);
  }
  clear();
  // showing: what is on the glass; wanted: what should be; fade 0..1; since: when `showing` began (ms).
  // stale: the texture does not hold what `showing` says (it changed out of view).
  // reading: the stream's last `screen` reading, from which `wanted` is worked out again when a copy is added.
  const state = {showing: 'off', wanted: 'off', fade: 0, since: 0, last: -Infinity, first: true, still: false, stale: false, reading: null};
  const ease = k => k * k * (3 - 2 * k);
  return {
    texture: target.texture, target, names, materials, draw, state, rate: SCREEN_HZ,
    set(reading) {state.reading = reading; state.wanted = screenShows(reading, names);},
    /**
     * Take one more copy (a theme of a PC's own brings it): true when it is taken. False,
     * and nothing changes, for what is not a copy (a theme's name, two to twelve small
     * letters, and GLSL as text), a name the glass has already, uniforms() that throw, and
     * GLSL that does not compile on this device (said in the console). What the glass
     * should show is then worked out again from the last reading, so a copy that arrives
     * while its theme plays comes up from the glow as a theme change does.
     */
    add(scene) {
      if (!scene || typeof scene.name !== 'string' || !/^[a-z]{2,12}$/.test(scene.name) || scene.name === 'off'
          || materials.has(scene.name) || typeof scene.glsl !== 'string'
          || (scene.uniforms !== undefined && typeof scene.uniforms !== 'function')) return false;
      let made;
      try {made = material(scene);} catch (error) {console.warn(`The monitor's copy of ${scene.name} is left out: ${error}`); return false;}
      const fault = compileFault(renderer, made.fragmentShader);
      if (fault) {
        made.dispose();
        console.warn(`The monitor's copy of ${scene.name} is left out: its GLSL does not compile here.\n${fault}`);
        return false;
      }
      materials.set(scene.name, made); names.push(scene.name);
      state.wanted = screenShows(state.reading, names);
      return true;
    },
    // Whether a picture is on the glass (for the light it throws).
    get lit() {return state.showing !== 'off' && state.fade > 0;},
    // Whether a moving copy is on the glass (the part that costs a device anything).
    get playing() {return names.includes(state.showing);},
    update(now, seen = true) {
      if (!seen) {
        if (state.showing !== state.wanted || state.fade < 1) {
          Object.assign(state, {showing: state.wanted, since: now, fade: 1, first: false, still: false, stale: true});
        }
        return false;
      }
      if (state.stale) {state.stale = false; state.last = -Infinity;}
      else if (state.showing === state.wanted && state.fade >= 1 && state.still) return false;
      const dt = Math.min(.1, Math.max(0, (now - state.last) / 1000));
      if (now - state.last < 1000 / this.rate - 1) return false;
      state.last = now;
      if (state.showing !== state.wanted) {
        // To black, then the new picture up from black.
        state.fade = state.showing === 'off' ? 0 : Math.max(0, state.fade - dt / FADES.dim);
        if (state.fade <= 0) {state.first = !names.includes(state.showing); state.showing = state.wanted; state.since = now; state.still = false;}
      } else if (state.fade < 1) state.fade = Math.min(1, state.fade + dt / (state.first ? FADES.first : FADES.rise));
      if (state.showing === 'off') {clear(); state.fade = 1; state.still = true; return true;}
      draw(state.showing, (now - state.since) / 1000, ease(state.fade));
      // The plain glow does not move: once it is fully up it is drawn no more.
      state.still = state.showing === 'glow' && state.fade >= 1;
      return true;
    },
    dispose() {target.dispose(); quad.geometry.dispose(); materials.forEach(material => material.dispose());},
  };
}
