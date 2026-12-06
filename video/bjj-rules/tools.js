// Preview helpers. Usage:
//   node tools.js sheet 0,1,2 out.png      -> contact sheet of scenario keyframes
//   node tools.js frames 0.5,3,7.6 out.png -> full frames at given times, side by side (half size)
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [mode, list, out] = process.argv.slice(2);
  const browser = await chromium.launch();
  if (mode === 'sheet' || mode === 'strip') {
    const page = await browser.newPage({ viewport: { width: 2800, height: 1200 }, deviceScaleFactor: 1 });
    page.on('console', m => console.log('[page]', m.text())); page.on('pageerror', e => console.log('[pageerror]', e.message));
    await page.goto('file://' + path.join(__dirname, 'index.html'));
    await page.waitForFunction('window.READY === true');
    if (mode === 'strip') await page.evaluate(ids => strip(ids), list.split(',').map(Number)); else await page.evaluate(ids => sheet(ids), list === 'all' ? null : list.split(',').map(Number));
    await page.locator('#sheet').screenshot({ path: out });
  } else {
    const times = list.split(',').map(Number);
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 0.5 });
    page.on('console', m => console.log('[page]', m.text())); page.on('pageerror', e => console.log('[pageerror]', e.message));
    await page.goto('file://' + path.join(__dirname, 'index.html'));
    await page.waitForFunction('window.READY === true');
    const total = await page.evaluate('TOTAL'); console.log('TOTAL', total);
    const shots = [];
    for (const t of times) { await page.evaluate(t => renderAt(t), t); shots.push((await page.screenshot({ type: 'png' })).toString('base64')); }
    const p2 = await browser.newPage({ viewport: { width: 540 * times.length, height: 960 }, deviceScaleFactor: 1 });
    await p2.setContent('<body style="margin:0;display:flex">' + shots.map(s => `<img style="width:540px;height:960px" src="data:image/png;base64,${s}">`).join('') + '</body>');
    await p2.screenshot({ path: out });
  }
  await browser.close();
})();
