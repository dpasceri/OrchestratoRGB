// The pictures of tools/twin.py: the 3D page at `origin`, drawn by headless Chromium on
// the real graphics card, one picture of each view whenever a line arrives on stdin.
//
//   node tools/twin_shot.mjs http://127.0.0.1:PORT OUT_DIR desk,second
//
// It says "ready" when the page stands, with the page's own tabs after it ("ready
// pc,front,back,desk"), then for each line it is given (a picture's first name, like
// f003) it takes OUT_DIR/f003-<view>.png for every view and says "done". Views are the
// page's own tabs (the slave's is `second`); a page has those of what its PC has. The
// line "places" is no picture: it asks the page where its lights are (its own
// window.__case, case-view.js) and says it on one line, "places" and the page's JSON,
// once the page has had its lights' layout and two asks a second apart agree, or
// "places none" when the page has said nothing whole within PLACES_MS. How
// Chromium is started, and why a blank page is drawn first, is in .claude/skills/verify/SKILL.md.
// playwright-core and Chromium are taken from the project's own folder for them
// (orchestratorgb/pc/pictures.py): tools/twin.py hands their two paths over in TWIN_PLAYWRIGHT (the
// library's folder) and TWIN_CHROMIUM (the program), and there is nowhere else to look.
// The screen saver is looked at about once a second while the page is drawn (`systemctl
// --user is-active rgb-screensaver`, or TWIN_SAVER_CHECK, a shell command that succeeds
// while it shows): when it shows, this says "saver" and ends, and tools/twin.py stops.
// Nothing is drawn beside it.
import { createRequire } from 'node:module';
import { createInterface } from 'node:readline';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';

const [,, origin, out, viewList = 'desk,second'] = process.argv;
const views = viewList.split(',').filter(Boolean);
const {TWIN_PLAYWRIGHT: playwright, TWIN_CHROMIUM: executablePath} = process.env;
if (!playwright || !executablePath) {
  console.error('twin_shot.mjs: TWIN_PLAYWRIGHT and TWIN_CHROMIUM name its two programs, and tools/twin.py hands them over');
  console.log('failed');
  process.exit(1);
}
// A require from a file in that folder (the file need not be there) is resolved from the folder itself.
const require = createRequire(resolve(playwright, 'require.js'));
const { chromium } = require('playwright-core');
const SIZE = {width: 1600, height: 900};

function saverShows() {
  const [command, ...args] = process.env.TWIN_SAVER_CHECK ? ['sh', '-c', process.env.TWIN_SAVER_CHECK]
    : ['systemctl', '--user', 'is-active', '--quiet', 'rgb-screensaver'];
  try {execFileSync(command, args, {stdio: 'ignore', timeout: 10000}); return true;} catch (_) {return false;}
}
let browser = null;
async function stopIfSaver() {
  if (!saverShows()) return;
  console.log('saver');
  if (browser) await browser.close();
  process.exit(3);
}
async function pause(page, ms) {                // a wait in slices of a second, the screen saver looked at before each
  for (let left = ms; left > 0; left -= 1000) {
    await stopIfSaver();
    await page.waitForTimeout(Math.min(1000, left));
  }
}

await stopIfSaver();
browser = await chromium.launch({executablePath,
  args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=vulkan', '--enable-features=Vulkan', '--disable-vulkan-surface']});
let page = null;
for (let attempt = 0; attempt < 5 && !page; attempt++) {
  await stopIfSaver();
  const context = await browser.newContext({viewport: SIZE, deviceScaleFactor: 2, reducedMotion: 'reduce'});
  const trying = await context.newPage();
  await trying.goto('about:blank');
  await trying.evaluate(() => {const c = document.createElement('canvas'); document.body.append(c); const gl = c.getContext('webgl2'); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.finish();});
  await pause(trying, 1200);
  await trying.goto(origin + '/case', {waitUntil: 'domcontentloaded'});
  await pause(trying, 8000);
  if (await trying.evaluate(() => document.documentElement.classList.contains('failed'))) {await context.close(); continue;}
  page = trying;
}
if (!page) {console.log('failed'); await browser.close(); process.exit(1);}
console.log(`ready ${(await page.evaluate(() => [...document.querySelectorAll('[data-view]')].map(button => button.dataset.view))).join(',')}`);
// Where the page's lights are, as its own window.__case says (case-view.js): its JSON, once
// the page has had its lights' layout and two asks a second apart agree, else 'none'.
const PLACES_MS = 30000;
async function places() {
  let last = null;
  for (let waited = 0; waited <= PLACES_MS; waited += 1000) {
    await stopIfSaver();
    const now = await page.evaluate(() => {const said = window.__case?.places?.(); return said ? JSON.stringify(said) : null;}).catch(() => null);
    if (now !== null && JSON.parse(now).layout === true && now === last) return now;
    last = now;
    await page.waitForTimeout(1000);
  }
  return 'none';
}
let shown = null;
for await (const line of createInterface({input: process.stdin})) {
  const name = line.trim();
  if (name === 'places') {console.log(`places ${await places()}`); continue;}
  if (!/^[a-z0-9-]{1,40}$/.test(name)) continue;
  for (const view of views) {
    await stopIfSaver();
    if (view !== shown) {await page.click(`[data-view="${view}"]`); await pause(page, 1500); shown = view;}
    await pause(page, 250);
    await page.screenshot({path: `${out}/${name}-${view}.png`});
  }
  console.log('done');
}
await browser.close();
