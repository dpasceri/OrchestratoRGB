// The pictures and the measures of tools/theme.py's `monitor` part: a theme's copy for the
// drawn monitor of the 3D page (its monitor_copy.js), drawn by headless Chromium on a real
// graphics card through the page's own code (orchestratorgb/page/case-screen.js: createScreen,
// and `add`, which the page hands every copy to), beside the project's three copies.
//
//   node tools/monitor_shot.mjs COPY.js OUT_DIR 0,2,4 CARD
//
// It prints one line, "result" and JSON: whether the glass took the copy (`taken`, and the
// console's words where it did not), for each moment of the list (show seconds from when the copy
// began to show) its picture as the glass holds it, OUT_DIR/monitor-<t>.png at 384 x 162, and
// four times larger through a soft filter as the glass is seen, monitor-<t>-x4.png, with the
// mean and the brightest of its pixels (0..255, the picture's own sRGB); whether the same moment
// drawn twice, with others between, gave the very same picture (`stateless`); the same mean and
// brightest of each of the project's three at those moments (`light`); and what one picture costs
// on the card, in milliseconds, for the copy and for each of the project's three (`ms`: measured
// on a picture of a hundred times the pixels and shared out, since one this small costs a desktop
// card almost nothing).
// Or it prints "saver" when the screen saver shows (it draws nothing beside it, and looks once
// before and once after the browser starts), or "failed" and why.
//
// CARD is the card to draw on as DRI_PRIME names one (tools/theme.py hands the monitor's);
// TWIN_CARD in the environment, a spare card tools/theme.py found free, comes first. The files
// are handed to the page by Playwright's routes on a made-up origin: no server is stood up, and
// the page reaches nothing else. playwright-core and Chromium are those of the project's own
// folder for them (orchestratorgb/pc/pictures.py), handed over in TWIN_PLAYWRIGHT and
// TWIN_CHROMIUM, as tools/twin_shot.mjs has them. How Chromium is started, and why a blank
// canvas is drawn first, is in .claude/skills/verify/SKILL.md.
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const [,, copyPath, out, momentList = '0,2,4', card = ''] = process.argv;
const {TWIN_PLAYWRIGHT: playwright, TWIN_CHROMIUM: executablePath} = process.env;
const say = (word, value) => console.log(value === undefined ? word : `${word} ${JSON.stringify(value)}`);
if (!copyPath || !out || !playwright || !executablePath) {
  say('failed', 'monitor_shot.mjs: COPY.js OUT_DIR MOMENTS CARD, with TWIN_PLAYWRIGHT and TWIN_CHROMIUM naming its two programs');
  process.exit(1);
}
const moments = momentList.split(',').map(Number).filter(Number.isFinite);
const PAGE = resolve(new URL('../orchestratorgb/page/', import.meta.url).pathname);
const ORIGIN = 'http://monitor-copy.invalid';
const PROJECT = ['ember', 'beads', 'firefly'];
const FILES = {
  '/': ['<!DOCTYPE html><meta charset="utf-8"><title>monitor copy</title><body style="margin:0;background:#000"></body>', 'text/html'],
  '/three/three.module.min.js': [readFileSync(resolve(PAGE, 'vendor/three/three.module.min.js')), 'text/javascript'],
  '/three/three.core.min.js': [readFileSync(resolve(PAGE, 'vendor/three/three.core.min.js')), 'text/javascript'],
  '/case-screen.js': [readFileSync(resolve(PAGE, 'case-screen.js')), 'text/javascript'],
  '/copy.js': [readFileSync(copyPath), 'text/javascript'],
  ...Object.fromEntries(PROJECT.map(name => [`/case-screen-${name}.js`, [readFileSync(resolve(PAGE, `case-screen-${name}.js`)), 'text/javascript']])),
};

const require = createRequire(resolve(playwright, 'require.js'));
const { chromium } = require('playwright-core');
const browser = await chromium.launch({executablePath, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']});
try {
  const context = await browser.newContext({viewport: {width: 800, height: 400}});
  await context.route('**/*', route => {
    const url = new URL(route.request().url());
    const file = url.origin === ORIGIN ? FILES[url.pathname] : undefined;
    return file ? route.fulfill({status: 200, contentType: file[1], body: file[0]}) : route.abort();
  });
  const page = await context.newPage();
  const said = [];
  page.on('console', message => said.push(message.text()));
  page.on('pageerror', error => said.push(String(error)));
  await page.goto(`${ORIGIN}/`);
  const result = await page.evaluate(async ({moments, project}) => {
    const T = await import('/three/three.module.min.js');
    const {createScreen, SCREEN_SIZE} = await import('/case-screen.js');
    const [w, h] = SCREEN_SIZE;
    const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h; document.body.append(canvas);
    const renderer = new T.WebGLRenderer({canvas, antialias: false}), gl = renderer.getContext();
    const screen = createScreen(T, renderer, []);
    let copy;
    try {copy = await import('/copy.js');} catch (error) {return {taken: false, why: `it does not load: ${error}`};}
    const taken = screen.add({...copy.SCENE, name: 'copy'});
    if (!taken) return {taken, why: 'the glass did not take it'};
    for (const name of project) screen.add({...(await import(`/case-screen-${name}.js`)).SCENE, name});
    const pixels = new Uint8Array(w * h * 4);
    const read = (name, t) => {screen.draw(name, t, 1); renderer.readRenderTargetPixels(screen.target, 0, 0, w, h, pixels); return pixels.slice();};
    // the picture as the glass holds it (its rows from the top), and four times larger through a soft filter
    const png = (bytes, scale) => {
      const flat = document.createElement('canvas'); flat.width = w; flat.height = h;
      const image = flat.getContext('2d').createImageData(w, h);
      for (let y = 0; y < h; y++) image.data.set(bytes.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4);
      for (let k = 3; k < image.data.length; k += 4) image.data[k] = 255;
      flat.getContext('2d').putImageData(image, 0, 0);
      if (scale === 1) return flat.toDataURL('image/png');
      const big = document.createElement('canvas'); big.width = w * scale; big.height = h * scale;
      const pen = big.getContext('2d'); pen.imageSmoothingEnabled = true; pen.imageSmoothingQuality = 'high';
      pen.drawImage(flat, 0, 0, big.width, big.height);
      return big.toDataURL('image/png');
    };
    const pictures = moments.map(t => {
      const bytes = read('copy', t);
      let sum = 0, most = 0;
      for (let k = 0; k < bytes.length; k += 4) {const v = Math.max(bytes[k], bytes[k + 1], bytes[k + 2]); sum += v; most = Math.max(most, v);}
      return {t, mean: sum / (w * h), brightest: most, png: png(bytes, 1), x4: png(bytes, 4)};
    });
    // the same moment twice, with others drawn between
    const first = read('copy', 7.25); read('copy', 0.5); read('copy', 31.0);
    const again = read('copy', 7.25);
    const stateless = first.every((v, k) => v === again[k]);
    // the project's three at the same moments, to say the copy's light beside theirs
    const light = Object.fromEntries(project.map(name => [name, moments.map(t => {
      const bytes = read(name, t);
      let sum = 0, most = 0;
      for (let k = 0; k < bytes.length; k += 4) {const v = Math.max(bytes[k], bytes[k + 1], bytes[k + 2]); sum += v; most = Math.max(most, v);}
      return {t, mean: sum / (w * h), brightest: most};
    })]));
    // What one picture costs. It is drawn in software, where a picture's time follows the work its
    // every pixel does, as on a small device (a desktop card draws these in microseconds, and its
    // own overheads would be all that is measured). The median of five runs of ten, each run waited
    // out by reading a pixel back (finish() does not wait in a browser). The plain glow, which costs
    // next to nothing, is measured too (`glow`).
    const dot = new Uint8Array(4);
    const cost = name => {
      const material = screen.materials.get(name);
      quad.material = material; material.uniforms.uFade.value = 1; renderer.setRenderTarget(screen.target);
      const done = () => gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, dot);
      material.uniforms.uTime.value = 3; renderer.render(stage, camera); done();
      const runs = [];
      for (let run = 0; run < 5; run++) {
        const began = performance.now();
        for (let k = 0; k < 10; k++) {material.uniforms.uTime.value = 10 + run * 2 + k / 30; renderer.render(stage, camera);}
        done();
        runs.push((performance.now() - began) / 10);
      }
      renderer.setRenderTarget(null);
      return runs.sort((a, b) => a - b)[2];
    };
    const quad = new T.Mesh(new T.PlaneGeometry(2, 2)), stage = new T.Scene(), camera = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    quad.frustumCulled = false; stage.add(quad);
    const ms = Object.fromEntries(['glow', 'copy', ...project].map(name => [name, cost(name)]));
    return {taken, lost: gl.isContextLost(), pictures, stateless, ms, light,
      renderer: gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER)};
  }, {moments, project: PROJECT});
  for (const picture of result.pictures ?? []) {
    const stem = `monitor-${String(picture.t).replace(/[^0-9.]/g, '')}`;
    picture.path = resolve(out, `${stem}.png`); picture.big = resolve(out, `${stem}-x4.png`);
    writeFileSync(picture.path, Buffer.from(picture.png.split(',')[1], 'base64'));
    writeFileSync(picture.big, Buffer.from(picture.x4.split(',')[1], 'base64'));
    delete picture.png; delete picture.x4;
  }
  say('result', {...result, said: said.filter(line => !/KHR_parallel_shader_compile|GPU stall due to ReadPixels/.test(line)).slice(0, 20)});
} catch (error) {
  say('failed', String(error?.stack ?? error).slice(0, 2000));
  process.exitCode = 1;
} finally {
  await browser.close();
}
