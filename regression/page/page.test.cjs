// The prototype in a browser: every page at three sizes, then the controls that matter.
const {test, before, after} = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const URL_ = pathToFileURL(path.join(__dirname, '../../prototype/index.html')).href;
const PAGES = ['home', 'music', 'rm', 'heat', 'smoker', 'house', 'cams', 'car', 'mesh', 'printer', 'lab', 'setup'];
let browser;
before(async () => { browser = await chromium.launch(); });
after(async () => { await browser.close(); });

async function open(width = 1280, height = 860) {
  const p = await browser.newPage({viewport: {width, height}});
  p.setDefaultTimeout(5000);
  await p.route(/^https?:/, r => r.abort());   // tests never leave the computer
  p.errors = [];
  p.on('pageerror', e => p.errors.push(e.message));
  await p.goto(URL_);
  p.dial = i => p.locator(i).getAttribute('aria-valuetext');
  p.open = async k => { await p.click('[data-a=more]'); await p.click(`.pick [data-a="go,${k}"]`); };
  p.hold = async s => { await p.locator(s).hover(); await p.mouse.down(); await p.waitForTimeout(1200); await p.mouse.up(); };
  p.done = async () => { assert.deepEqual(p.errors, []); await p.close(); };
  return p;
}

for (const [name, w, h] of [['wide', 1280, 860], ['pane', 720, 900], ['phone', 390, 844]]) {
  test(`every page fits: ${name}`, async () => {
    const p = await open(w, h);
    for (const k of PAGES) {
      await p.open(k);
      const [inside, outside] = await p.evaluate(() => {
        const m = document.getElementById('main');
        return [m.scrollWidth - m.clientWidth, document.documentElement.scrollWidth - innerWidth];
      });
      assert.ok(inside <= 0 && outside <= 0, `${k} scrolls sideways`);
    }
    await p.done();
  });
}

test('rooms: dim a light with the dial, then everything off and undo', async () => {
  const p = await open(), on = p.locator('[data-a="fl,4"]');
  await p.open('rm');
  await p.click('[data-a^="rm,"] >> text=Kitchen');
  await p.locator('.dc', {hasText: 'Cabinets'}).locator('.dl').click();
  await p.click('[data-k="bot,-1"]');
  assert.equal(await p.dial('#k-bot'), '95%, Cabinets');
  await on.click();
  const before_ = await on.innerText();
  await p.hold('[data-hold="off,all"]');
  assert.equal(await on.innerText(), 'On now: 1');      // the dehumidifier stays on
  await p.click('[data-a=undo]');
  assert.equal(await on.innerText(), before_);
  await p.done();
});

test('smoker: a turn only proposes, a press sets', async () => {
  const p = await open();
  await p.open('smoker');
  for (let i = 0; i < 4; i++) await p.click('[data-k="bot,1"]');
  assert.match(await p.dial('#k-bot'), /^270°F, Press to set/);
  await p.click('[data-a=no]');
  assert.match(await p.dial('#k-bot'), /^250°F/);
  await p.click('[data-k="bot,1"]');
  await p.click('#k-bot');
  assert.match(await p.dial('#k-bot'), /^255°F, Now/);
  await p.done();
});

test('heating: the bottom dial sets heat to', async () => {
  const p = await open();
  await p.open('heat');
  for (let i = 0; i < 3; i++) await p.click('[data-k="bot,1"]');
  assert.match(await p.dial('#k-bot'), /^72°F/);
  await p.done();
});

test('hold: a tap never moves a garage door', async () => {
  const p = await open(), door = p.locator('[data-hold="gar,g1"]');
  await p.open('house');
  await door.click();
  assert.equal(await door.innerText(), 'Hold to open');
  await p.hold('[data-hold="gar,g1"]');
  assert.equal(await door.innerText(), 'Hold to close');
  await p.done();
});
