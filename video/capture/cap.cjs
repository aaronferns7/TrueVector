// node cap.cjs F0 F1 OUTDIR DSF [STEP] [PREROLL]  -- frame-exact capture of the TrueVector app (virtual time)
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const P = require('./plan.cjs');
const [f0, f1] = [+process.argv[2], +process.argv[3]]; const out = process.argv[4]; const dsf = +(process.argv[5] || 1);
const step = +(process.argv[6] || 1); const pre = +(process.argv[7] || 24);
fs.mkdirSync(out, { recursive: true });
const CSS = (p) => `
.navview .topbar{transform:translateY(${(-(1 - p) * 130).toFixed(1)}px)}
.navview .stack-left{transform:translateX(${(-(1 - p) * 440).toFixed(1)}px)}
.navview .stack-right,.navview .map-ctrl{transform:translateX(${((1 - p) * 520).toFixed(1)}px)}
.navview .bottom-center,.navview .replay{transform:translateY(${((1 - p) * 220).toFixed(1)}px)}
.navview .bottom-center{translate:-50% 0}
`;
(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--hide-scrollbars'] });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: dsf });
  await p.goto('http://localhost:' + (process.env.PORT || 5174) + '/#fly'); await p.waitForTimeout(9000);
  await p.evaluate(async () => { const m = await import('/src/nav/store.ts'); window.__navm = m.nav; m.nav.set({ playing: false, follow: true });
    const st = document.createElement('style'); st.id = 'capcss'; document.head.appendChild(st); });
  const cdp = await p.context().newCDPSession(p);
  await cdp.send('Emulation.setVirtualTimePolicy', { policy: 'pause' });
  const adv = (ms) => new Promise(async (res) => { cdp.once('Emulation.virtualTimeBudgetExpired', res); await cdp.send('Emulation.setVirtualTimePolicy', { policy: 'advance', budget: ms }); });
  const meta = {}; const mouse = fs.existsSync('mouse.json') ? JSON.parse(fs.readFileSync('mouse.json')) : {};
  const t0 = Date.now(); let n = 0;
  for (let f = f0 - pre; f <= f1; f++) {
    const capture = f >= f0 && (f - f0) % step === 0;
    const file = path.join(out, `a${String(f).padStart(5, '0')}.jpg`);
    const fr = P.frame(f);
    const info = await p.evaluate(([fr, css]) => {
      const nav = window.__navm; nav.set({ t: fr.ts, playing: false, ...fr.ui });
      const a = window.__cap ? window.__cap.aircraft(fr.ts) : [0, 0, 0];
      window.__capCam = { pos: [a[0] + fr.off[0], a[1] + fr.off[1], a[2] + fr.off[2]], tgt: a, fov: 42 };
      document.getElementById('capcss').textContent = css;
      return 1;
    }, [fr, CSS(fr.panels)]);
    const m = mouse[f]; if (m) await p.mouse.move(m[0], m[1]);
    await adv(1000 / 30);
    if (!capture) continue;
    if (fs.existsSync(file)) continue;
    const r = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 93 });
    fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
    // projections + element rects for the compositor
    meta[f] = await p.evaluate(() => {
      const c = window.__cap; const out = {};
      if (c) { const T = c.camera.position.constructor; const v = new T(...c.aircraft(window.__navm.get().t)).project(c.camera); out.ac = [(v.x + 1) * 960, (1 - v.y) * 540, v.z]; }
      const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map((x) => Math.round(x * 10) / 10); };
      out.chain = [...document.querySelectorAll('.chain-dot')].map(rect);
      out.left = rect(document.querySelector('.stack-left')); out.right = rect(document.querySelector('.stack-right'));
      out.secs = [...document.querySelectorAll('.stack section')].map((e) => [e.className, rect(e)]);
      out.why = rect(document.querySelector('.link-btn')); out.replay = rect(document.querySelector('.replay'));
      out.markers = [...document.querySelectorAll('.marker')].map((e) => [e.textContent, rect(e)]);
      out.tabs = [...document.querySelectorAll('.tabs button')].map(rect); out.speeds = [...document.querySelectorAll('.speeds button')].map(rect);
      out.scrub = rect(document.querySelector('.scrub')); out.tag = rect(document.getElementById('spoof-tag'));
      return out;
    });
    meta[f].ts = fr.ts; n++;
    if (n % 10 === 0) console.log('frame', f, ((Date.now() - t0) / n / 1000).toFixed(2), 's/frame', { flush: true });
  }
  fs.writeFileSync(path.join(out, `meta_${f0}_${f1}.json`), JSON.stringify(meta));
  console.log('DONE', f0, f1, n); await b.close();
})();
