// The pictures of tools/verify/page.py: the 3D page at `url`, drawn by headless
// Chromium, one picture of each of its tabs, and what a person would notice on the
// way: the page's `failed` class, what it says in its console and uncaught errors, a
// lost WebGL context, a tab's button that a tap does not reach, the stream's events as
// they came in, and whether the page could have lowered its own quality. A page that
// has no tab at all (a PC whose config names nothing the page draws) gets one picture
// as it stands, `page`, and what it says there is in the report (`says_nothing`).
//
//   node tools/verify/page_shot.mjs '{"url": "http://127.0.0.1:27602/case", "out": "DIR"}'
//
// The one argument is JSON: `url` and `out` (the folder the pictures go into), and
// optionally `views` (tab names; every tab the page has when not given), `phone`
// (true: a phone's page, 390 × 680), `scale` (device pixels to a CSS pixel; the page
// draws at most 2), `software` (true: SwiftShader instead of the graphics card),
// `motion` (true: the page moves as a person sees it, cameras flying and fans turning;
// by default it is told the viewer prefers reduced motion), `events` (stream events to
// wait for before the first picture), `settle_ms` (how long the page stands once those
// are in), `frames` (frames drawn after a tab is pressed before its picture) and
// `freeze` (true: the page's clock is this script's, see FROZEN below). It prints one
// JSON report on stdout when done; notes go to stderr. `could_not_run` in it says why
// no pictures could be taken at all (Chromium did not start, the page did not answer,
// the screen saver came); that is no verdict on the page.
//
// The page is only read: every request it makes that is not a GET is stopped and
// listed (pressing the drawn deck would send one). A tab is pressed as a person presses
// it, by a click (a tap on a phone) at its button's middle, and only when the button is
// what a tap there reaches. How Chromium is started, and why a WebGL context is made on
// a blank page a second before the page, is in .claude/skills/verify/SKILL.md. playwright-core and
// Chromium are taken from the project's own folder for them (ledlab/pictures.py):
// tools/verify/page.py hands their two paths over in PAGE_PLAYWRIGHT (the library's folder)
// and PAGE_CHROMIUM (the program), and there is nowhere else to look. The screen saver is
// looked at (`systemctl --user is-active rgb-screensaver`, or PAGE_SAVER_CHECK, a shell
// command that succeeds while it shows) before Chromium starts, about once a second while
// it is up, and before each tab: nothing is drawn beside it, and when it starts the drawing
// stops at once (LOOK_MS).
import { createRequire } from 'node:module';
import { mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join, resolve } from 'node:path';

const asked = JSON.parse(process.argv[2] ?? '{}');
const note = text => process.stderr.write(`page_shot: ${text}\n`);
const started = Date.now();
const since = () => Date.now() - started;
const firstLine = error => String(error?.message || error).split('\n')[0];
let step = 'finding Chromium';

// The page shapes docs/VIEWER.md ("The tabs") checks the tabs at: a desktop window and a phone.
const SIZE = asked.phone ? {width: 390, height: 680} : {width: 1600, height: 900};
const SCALE = asked.scale ?? 1;
// What the page needs before its first picture is right: the lights' layout and a
// frame of them, where the cables go, which sticks are in, what the monitor's glass
// shows and where its cable is, the slave's map and the saved fans.
const EVENTS = asked.events ?? ['lighting-layout', 'lighting', 'usb', 'memory', 'screen', 'display', 'machines', 'layout'];
// A light's spill on the case follows a change with a share of what is left each frame
// (case-view.js, renderFrame: exp(-2 s) of it after s seconds); two loads drew the same
// pixels only once that was below what a 32-bit float tells apart, some 9 s after the
// last light came (four seconds left a hundred pixels a level apart, measured).
const SETTLE_MS = asked.settle_ms ?? 10000;
const FRAMES = asked.frames ?? 8;                // after a tab: the camera stands at once; the floor's mirror is drawn every other frame
// With motion a tab's camera flies there in 950 ms (case-view.js, setView): a little more, on the frames' 16 ms.
const FLIGHT_MS = 1120;
const READY_MS = 45000, EVENTS_MS = 20000;
// With `freeze` the page's clock (its timers, animation frames and performance.now)
// is held and moved on by this script only, so every frame it draws is one asked for,
// 16 ms after the last. Its first frames are moved on to the moment the page says it
// is ready and no further; then the stream's first events all come in before the next
// frame is drawn. Without that, an older tree's page draws the key light's shadow from the
// floor mirror's camera on some loads, which sees only the parts nearest the floor, and two
// loads of one page do not give the same picture. The
// clock then goes no faster than the wall's: the page reads a stream that runs on the
// wall's time.
const FROZEN = Boolean(asked.freeze);
// Any time. The page's clock does not start on a frame's start: it starts at the wall's
// milliseconds between the clock's install and its pause, which a busy PC makes longer;
// it is moved on to one before anything is drawn.
const CLOCK_START = Date.UTC(2026, 0, 1);
// While Chromium is up it draws on the display card, so the screen saver is looked at
// this often all the while, as the screen saver's own tools look (ledlab/screensaver/
// tools.py, Lookout). Looked at only before each tab, it would go 15 to 25 s unwatched
// around each shoot's start-up.
const LOOK_MS = 1000;
const GPU = ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=vulkan', '--enable-features=Vulkan', '--disable-vulkan-surface'];
const SOFTWARE = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];

// In the page before its own scripts: count the frames the browser draws, lost WebGL
// contexts, and how slow frames have been, as the page itself counts them
// (case-view.js, renderFrame: a frame slower than 38 ms adds .02 to a share that keeps
// .98 of itself each frame; past .6 the page lowers its quality). `slow` here is the
// same sum over this counter's frames, which are the page's while it draws every frame;
// `peak` is its highest since the tab was pressed, `highest` over the whole visit.
const WATCH = () => {
  const shot = window.__pageShot = {frames: 0, lost: 0, slow: 0, peak: 0, highest: 0, slowFrames: 0, last: 0, counting: false};
  addEventListener('webglcontextlost', () => {shot.lost++;}, true);
  const tick = now => {
    if (shot.last && shot.counting) {
      const slow = (now - shot.last) / 1000 > .038;
      shot.slow = shot.slow * .98 + (slow ? .02 : 0); shot.slowFrames += slow ? 1 : 0;
      shot.peak = Math.max(shot.peak, shot.slow); shot.highest = Math.max(shot.highest, shot.slow);
    }
    shot.last = now; shot.frames++;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

// A still page: no CSS animation or transition runs while the pictures are taken. The
// screenshot's own way of stopping them acts only at the moment of the picture, and the
// status pill's glow and a tab button's fade were caught half way, so two loads of one
// page did not give the same picture (measured, and again with
// motion: a group's rounded end after its button's fade). With `motion` and no `freeze`
// the page moves as it does for a person; frozen, its clock is held and CSS, which runs
// on the wall's time, is stopped too.
const STILL = () => addEventListener('DOMContentLoaded', () => {
  const style = document.createElement('style');
  style.textContent = '*,*::before,*::after{animation:none!important;transition:none!important}';
  document.head.append(style);
});

// The same numbers from Math.random every load (mulberry32 from a fixed seed): the page
// starts each fan's air stream where it says (case-motion.js), and two loads drew them
// at different places.
const SEEDED = () => {
  let seed = 0x2545f491;
  Math.random = () => {
    seed = seed + 0x6d2b79f5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
};

function saverShows() {
  const [command, ...args] = process.env.PAGE_SAVER_CHECK ? ['sh', '-c', process.env.PAGE_SAVER_CHECK]
    : ['systemctl', '--user', 'is-active', '--quiet', 'rgb-screensaver'];
  try {execFileSync(command, args, {stdio: 'ignore', timeout: 10000}); return true;} catch (_) {return false;}
}

const report = {url: asked.url, size: [SIZE.width, SIZE.height], scale: SCALE, phone: Boolean(asked.phone), software: Boolean(asked.software),
  motion: Boolean(asked.motion), frozen: FROZEN, chromium: '', could_not_run: '', crashed: false, ready: false, ready_ms: null, failed: false, error: '',
  lost: 0, console: [], page_errors: [], bad_responses: [], blocked: [], loaded: [], events: {}, missing_events: [], views_on_page: [], views: [],
  says_nothing: '', slow_peak: 0, slow_frames: 0, timings: {}};
let browser = null, closing = false, lookout = null;
// Why the drawing stopped in the middle, once it has: the browser is closed at once, and
// every step after it fails.
let stopped = '';
const stop = why => {
  if (stopped) return;
  stopped = why; closing = true;
  browser?.close().catch(() => {});
};
try {
  if (saverShows()) throw new Error('the screen saver shows');
  const {PAGE_PLAYWRIGHT: playwright, PAGE_CHROMIUM: executablePath} = process.env;
  if (!playwright || !executablePath) throw new Error('PAGE_PLAYWRIGHT and PAGE_CHROMIUM name its two programs, and tools/verify/page.py hands them over');
  // A require from a file in that folder (the file need not be there) is resolved from the folder itself.
  const require = createRequire(resolve(playwright, 'require.js'));
  const { chromium } = require('playwright-core');
  mkdirSync(asked.out, {recursive: true});
  lookout = setInterval(() => {if (!closing && saverShows()) stop('the screen saver started');}, LOOK_MS);
  lookout.unref();
  step = 'starting Chromium';
  browser = await chromium.launch({executablePath, args: asked.software ? SOFTWARE : GPU});
  if (stopped) throw new Error(stopped);          // it started while Chromium did
  report.chromium = browser.version();
  step = 'setting the page up';
  const context = await browser.newContext({viewport: SIZE, deviceScaleFactor: SCALE, reducedMotion: asked.motion ? 'no-preference' : 'reduce',
    isMobile: Boolean(asked.phone), hasTouch: Boolean(asked.phone), colorScheme: 'dark'});
  if (FROZEN) {await context.clock.install({time: CLOCK_START}); await context.clock.pauseAt(CLOCK_START + 1600);}
  // Only reads leave the page.
  await context.route('**/*', route => {
    const request = route.request();
    if (['GET', 'HEAD'].includes(request.method())) return route.continue();
    report.blocked.push(`${request.method()} ${request.url()}`);
    return route.abort();
  });
  const page = await context.newPage();
  const origin = new URL(asked.url).origin;
  let slot = null;          // what happens while a tab is shown is also told with that tab
  page.on('console', message => {
    // The blank page's own WebGL context says it was let go when the page comes: not the page's.
    if (!['error', 'warning'].includes(message.type()) || message.location()?.url === 'about:blank') return;
    const line = `${message.type()}: ${message.text()} [${message.location()?.url ?? ''}]`.slice(0, 600);
    report.console.push(line); slot?.console.push(line);
  });
  page.on('pageerror', error => {
    const line = String(error?.stack || error).slice(0, 1200);
    report.page_errors.push(line); slot?.page_errors.push(line);
  });
  page.on('crash', () => {report.crashed = true;});
  page.on('response', response => {
    if (response.status() >= 400) report.bad_responses.push(`${response.status()} ${response.url()}`);
    const at = new URL(response.url());
    if (at.origin === origin && response.request().method() === 'GET' && [200, 304].includes(response.status()) && !report.loaded.includes(at.pathname))
      report.loaded.push(at.pathname);
  });
  page.on('requestfailed', request => {
    const why = request.failure()?.errorText ?? '';
    const stopped = why === 'net::ERR_ABORTED' && report.blocked.some(line => line.endsWith(' ' + request.url()));
    if (!stopped && !closing) report.bad_responses.push(`failed ${request.url()} ${why}`);
  });
  // The stream's events as the browser receives them (a CDP session of our own).
  const cdp = await context.newCDPSession(page);
  await cdp.send('Network.enable');
  cdp.on('Network.eventSourceMessageReceived', ({eventName}) => {
    const seen = report.events[eventName] ??= {count: 0, first_ms: since()};
    seen.count++;
  });

  // A WebGL context on a blank page a second before the page (.claude/skills/verify/SKILL.md).
  step = 'drawing on a blank page';
  await page.goto('about:blank');
  await page.evaluate(() => {const c = document.createElement('canvas'); document.body.append(c); const gl = c.getContext('webgl2'); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.finish();});
  await page.waitForTimeout(1200);
  await page.addInitScript(WATCH);
  if (!asked.motion || FROZEN) await page.addInitScript(STILL);
  await page.addInitScript(SEEDED);
  step = 'loading the page';
  const loadStart = since();
  await page.goto(asked.url, {waitUntil: 'domcontentloaded'});
  step = 'reading the page';
  if (FROZEN) {const at = await page.evaluate(() => performance.now()); await context.clock.runFor((16 - Math.round(at) % 16) % 16);}
  const state = () => page.evaluate(() => ({ready: document.documentElement.classList.contains('ready'), failed: document.documentElement.classList.contains('failed'),
    error: document.getElementById('error')?.hidden === false ? document.getElementById('error').textContent : '', lost: window.__pageShot?.lost ?? 0,
    peak: window.__pageShot?.peak ?? 0, highest: window.__pageShot?.highest ?? 0, slowFrames: window.__pageShot?.slowFrames ?? 0,
    frames: window.__pageShot?.frames ?? 0,
    canvas: (c => c ? [c.width, c.height] : null)(document.querySelector('#stage canvas')),
    pressed: [...document.querySelectorAll('[data-view][aria-pressed="true"]')].map(button => button.dataset.view)}));
  let now = await state(), odd = false;
  while (!now.ready && !now.failed && since() - loadStart < READY_MS) {
    // Frozen: up to a frame's start and across it in two steps, so that the frame that
    // follows the one the page gets ready in is never drawn in the same step.
    if (FROZEN) {await context.clock.runFor(odd ? 1 : 15); odd = !odd;} else await page.waitForTimeout(100);
    now = await state();
  }
  report.ready = now.ready; report.failed = now.failed; report.error = now.error; report.lost = now.lost;
  report.ready_ms = now.ready ? since() - loadStart : null;
  report.timings.ready_s = (since() - loadStart) / 1000;
  report.views_on_page = await page.evaluate(() => [...document.querySelectorAll('[data-view]')].map(button => ({view: button.dataset.view, label: button.textContent.trim(),
    group: button.parentElement?.getAttribute('aria-label') ?? ''})));
  // Frozen: the clock moved on by `ms`, never ahead of the wall's since `from`.
  const advance = async (ms, from = since()) => {
    for (let moved = 0; moved < ms; moved += 96) {
      await context.clock.runFor(Math.min(96, ms - moved));
      const ahead = Math.min(ms, moved + 96) - (since() - from);
      if (ahead > 0) await page.waitForTimeout(ahead);
    }
  };
  if (now.ready && !now.failed) {
    // From here the page draws every frame: count its slow ones.
    await page.evaluate(() => {window.__pageShot.counting = true; window.__pageShot.last = 0;});
    const waitStart = since();
    const missing = () => EVENTS.filter(name => !report.events[name]);
    while (missing().length && since() - waitStart < EVENTS_MS) await page.waitForTimeout(100);
    report.missing_events = missing();
    // Frozen: the events are in, and the page handles each as it comes, while no frame is drawn.
    if (FROZEN) await page.waitForTimeout(300);
    report.timings.events_s = (since() - waitStart) / 1000;
    const settled = since();
    if (FROZEN) {
      // The page's first frame since it got ready, as one jump of its clock: its drawing
      // began (its animation loop and the stream) when its own view of the page (an
      // IntersectionObserver) said it shows, which comes on the wall's time, anywhere in
      // a frame's 16 ms; the jump makes the first frame take the most a frame may (100
      // ms, case-view.js renderFrame) however late that was. The fans then turn the same
      // from it, load after load (else they turn a few degrees apart), and every
      // later frame and picture stands at the same time from it (the monitor's copy of the
      // screen saver is a picture of that time).
      await context.clock.fastForward(128);
      await advance(SETTLE_MS, settled);
    } else await page.waitForTimeout(SETTLE_MS);
    report.timings.settle_s = (since() - settled) / 1000;
    const views = asked.views?.length ? asked.views : report.views_on_page.map(one => one.view);
    for (const view of views) {
      step = `the ${view} tab`;
      if (saverShows()) throw new Error('the screen saver started');
      const begun = since();
      slot = {view, pressed: false, reached: false, under: '', failed: false, error: '', lost: 0, console: [], page_errors: [], picture: null, canvas: null,
        slow_peak: 0, frames: 0};
      // Where a tap on the tab's button lands: the button, or what covers it.
      const spot = await page.evaluate(view => {
        const button = document.querySelector(`[data-view="${CSS.escape(view)}"]`);
        if (!button) return null;
        const box = button.getBoundingClientRect(), x = box.left + box.width / 2, y = box.top + box.height / 2;
        const hit = box.width > 0 && box.height > 0 ? document.elementFromPoint(x, y) : null;
        const name = element => element ? element.tagName.toLowerCase() + (element.id ? '#' + element.id : '') + [...element.classList].map(name => '.' + name).join('') : 'nothing';
        window.__pageShot.peak = window.__pageShot.slow;
        return {x, y, reached: Boolean(hit && button.contains(hit)), under: hit && button.contains(hit) ? '' : name(hit)};
      }, view);
      if (spot?.reached) {
        if (asked.phone) await page.touchscreen.tap(spot.x, spot.y); else await page.mouse.click(spot.x, spot.y);
        const before = (await state()).frames;
        // The tab's frames: counted, not timed. With motion the camera flies there first.
        if (FROZEN) await advance(asked.motion ? FLIGHT_MS : 16 * FRAMES);
        else if (asked.motion) await page.waitForTimeout(1400);
        while ((await state()).frames < before + FRAMES && since() - begun < 10000) await page.waitForTimeout(20);
        const picture = join(asked.out, `${view}.png`);
        step = `taking the ${view} tab's picture`;
        await page.screenshot({path: picture, animations: 'disabled'});
        slot.picture = picture;
      }
      const after = await state();
      Object.assign(slot, {reached: Boolean(spot?.reached), under: spot?.under ?? '', pressed: after.pressed.includes(view) && after.pressed.length === 1,
        failed: after.failed, error: after.error, lost: after.lost, canvas: after.canvas, slow_peak: Number(after.peak.toFixed(3)), frames: after.frames,
        missing: !spot, ms: since() - begun});
      report.views.push(slot); slot = null;
    }
    // What the page says where nothing of the PC is drawn (its `nothing-drawn` line, shown
    // on a PC whose config names nothing the page has a drawing for), or ''.
    report.says_nothing = await page.evaluate(() => {const line = document.getElementById('nothing-drawn'); return line && !line.hidden ? line.textContent.trim() : '';});
    // A page with no tab has nothing to press: one picture of it as it stands (`page`).
    if (!views.length) {
      step = 'the page without tabs';
      if (saverShows()) throw new Error('the screen saver started');
      const begun = since(), before = (await state()).frames;
      slot = {view: 'page', tabless: true, pressed: true, reached: true, under: '', failed: false, error: '', lost: 0, console: [], page_errors: [], picture: null,
        canvas: null, slow_peak: 0, frames: 0};
      await page.evaluate(() => {window.__pageShot.peak = window.__pageShot.slow;});
      if (FROZEN) await advance(16 * FRAMES);
      while ((await state()).frames < before + FRAMES && since() - begun < 10000) await page.waitForTimeout(20);
      const picture = join(asked.out, 'page.png');
      await page.screenshot({path: picture, animations: 'disabled'});
      const after = await state();
      Object.assign(slot, {picture, failed: after.failed, error: after.error, lost: after.lost, canvas: after.canvas, slow_peak: Number(after.peak.toFixed(3)),
        frames: after.frames, missing: false, ms: since() - begun});
      report.views.push(slot); slot = null;
    }
    const last = await state();
    report.failed = last.failed; report.error = last.error; report.lost = last.lost;
    report.slow_peak = Number(last.highest.toFixed(3)); report.slow_frames = last.slowFrames;
  }
  report.timings.total_s = since() / 1000;
  closing = true;
  await browser.close(); browser = null;
} catch (error) {
  // No verdict on the page: the tool could not take its pictures (a page that crashed
  // its tab is one, `crashed`).
  report.could_not_run = `${step}: ${stopped || firstLine(error)}`;
  note(stopped ? `${stopped}: the drawing stopped` : String(error?.stack || error));
}
clearInterval(lookout);
closing = true;
if (browser) await browser.close().catch(() => {});
process.stdout.write(JSON.stringify(report) + '\n');
