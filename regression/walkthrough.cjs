// Opens every prototype page on desktop and phone: screenshots, inventory and the WALK- checks.
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const OUT = path.join(__dirname, 'out'), SHOTS = path.join(OUT, 'walkthrough');
fs.mkdirSync(SHOTS, {recursive: true});
(async () => {
  const b = await chromium.launch(), results = [], inv = {visitor: {}};
  for (const [who, width, height] of [['desktop', 1280, 900], ['phone', 390, 844]]) {
    const p = await b.newPage({viewport: {width, height}}), errors = [];
    p.on('pageerror', e => errors.push(e.message));
    await p.goto(pathToFileURL(path.join(__dirname, '../prototype/index.html')).href);
    await p.click('[data-a=more]');
    const menu = await p.locator('.pick [data-a^="go,"]').evaluateAll(l => l.map(e => ({id: e.dataset.a.slice(3), label: e.innerText.trim()})));
    await p.keyboard.press('Escape');
    const pages = [];
    for (const m of menu) {
      if (!await p.locator('.pick').count()) await p.click('[data-a=more]');
      await p.click(`.pick [data-a="go,${m.id}"]`);
      const shot = `walkthrough/${who}-${m.id}.png`;
      await p.screenshot({path: path.join(OUT, shot), fullPage: true});
      const wide = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      results.push({key: `${who} ${m.id}: no sideways scroll`, status: wide > 0 ? 'fail' : 'pass', detail: ''});
      pages.push({url: `#${m.id}`, title: m.label, screenshot: shot});
    }
    const labels = menu.map(m => m.label);
    results.push({key: `${who}: no duplicate menu labels`, status: new Set(labels).size === labels.length ? 'pass' : 'fail', detail: ''});
    results.push({key: `${who}: no script errors`, status: errors.length ? 'fail' : 'pass', detail: errors.join('; ')});
    inv.visitor[who] = {menu: labels, pages};
  }
  await b.close();
  fs.writeFileSync(path.join(OUT, 'walkthrough.json'), JSON.stringify(inv, null, 1));
  fs.writeFileSync(path.join(OUT, 'walkthrough-checks.json'), JSON.stringify({results}, null, 1));
  process.exit(results.some(r => r.status === 'fail') ? 1 : 0);
})();
