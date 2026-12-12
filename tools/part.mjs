// tools/part.py supplies the same picture programs and display card as verify/page.py.
// Only the checkout's drawing modules and three.js are served, inside the browser.
import {createRequire} from 'node:module';
import {execFileSync} from 'node:child_process';
import {mkdirSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const {PAGE_CHROMIUM, PAGE_PLAYWRIGHT} = process.env;
const {chromium} = createRequire(resolve(PAGE_PLAYWRIGHT, 'require.js'))('playwright-core');
const job = JSON.parse(process.argv[2]);
const assets = fileURLToPath(new URL('../orchestratorgb/page/', import.meta.url));
function showing() {
  try {execFileSync('systemctl', ['--user', 'is-active', '--quiet', 'rgb-screensaver']); return true;}
  catch (error) {if ([3, 4].includes(error.status)) return false; throw error;}
}
const origin = 'https://part.invalid';
const args = ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=vulkan', '--enable-features=Vulkan', '--disable-vulkan-surface'];
if (showing()) throw new Error('The screen saver is showing');
let browser, stopped = false;
const lookout = setInterval(() => {
  if (showing()) {stopped = true; browser?.close().catch(() => {});}
}, 1000);
try {
  browser = await chromium.launch({executablePath: PAGE_CHROMIUM, args});
  if (stopped || showing()) throw new Error('The screen saver started');
  const page = await browser.newPage();
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (url.pathname === '/') return route.fulfill({contentType: 'text/html', body: '<style>body{margin:0}</style>'});
    if (!/^\/(case-[a-z0-9-]+|fan-layout|vendor\/three\/three\.(core|module)\.min)\.js$/.test(url.pathname)) return route.abort();
    return route.fulfill({path: join(assets, url.pathname), contentType: 'text/javascript'});
  });
  await page.evaluate(() => document.createElement('canvas').getContext('webgl2').finish());
  await page.waitForTimeout(1200);
  await page.goto(origin);
  const cameras = await page.evaluate(async ({module, builder, setup}) => {
    const T = await import('/vendor/three/three.module.min.js'), part = await import('/' + module + '.js');
    const view = part[builder](T, ...(setup.args ?? [])), root = view.root ?? view;
    root.position.set(0, 0, 0); root.rotation.set(0, 0, 0);
    if (setup.paint && part[setup.paint](T, view, setup.source) === false) throw Error('Painting refused');
    const renderer = new T.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true});
    document.body.append(renderer.domElement);
    const scene = new T.Scene();
    if (setup.background !== undefined) scene.background = new T.Color(setup.background);
    scene.add(root, new T.HemisphereLight(0xffffff, 0xc4c7d2, 1.8));
    for (const [x, y, z, power] of [[-3, 4, 2, 2.6], [2, 1, -3, 3], [2, 0, 1, .7]]) {
      const light = new T.DirectionalLight(0xffffff, power);
      light.position.set(x, y, z); scene.add(light);
    }
    const {center, radius} = new T.Box3().setFromObject(root, true).getBoundingSphere(new T.Sphere());
    const cameras = {};
    for (const [name, direction] of Object.entries({front: [0,0,1], side: [1,0,0], top: [0,1,0], angle: [1,.7,1]})) {
      const eye = new T.Vector3(...direction).setLength(5.4 * radius).add(center);
      cameras[name] = {size: [1440,1440], eye: eye.toArray(), target: center.toArray(), fov: 22};
    }
    window.drawPart = ({eye, target, fov, size: [w,h], centre = [w/2, h/2]}) => {
      const camera = new T.PerspectiveCamera(fov, w/h, Math.max(1, new T.Vector3(...eye).distanceTo(center) - radius - 2), 100000);
      camera.position.fromArray(eye);
      if (eye[0] === target[0] && eye[2] === target[2]) camera.up.set(0,0,-1);
      camera.lookAt(...target);
      camera.setViewOffset(w,h,w/2-centre[0],h/2-centre[1],w,h);
      renderer.setSize(w,h); renderer.render(scene,camera);
      if (renderer.getContext().isContextLost() || !renderer.info.render.triangles) throw Error('No drawing');
    };
    return {...cameras, ...setup.cameras};
  }, job);
  mkdirSync(job.out, {recursive: true});
  for (const [name, camera] of Object.entries(cameras)) {
    if (showing()) throw new Error('The screen saver started');
    const [width, height] = camera.size;
    await page.setViewportSize({width, height});
    await page.evaluate(c => window.drawPart(c), camera);
    await page.screenshot({path: join(job.out, name + '.png'), omitBackground: true});
  }
} finally {
  clearInterval(lookout);
  await browser?.close();
}
