const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [, , outDir, a, b, mode] = process.argv;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.resolve(__dirname, 'overlay.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);
  if (mode === 'stills') {
    for (const t of a.split(',')) {
      await page.evaluate(x => window.setTime(x), parseFloat(t));
      await page.screenshot({ path: `${outDir}/still_${t}.png`, omitBackground: true });
    }
  } else {
    for (let f = parseInt(a); f < parseInt(b); f++) {
      await page.evaluate(x => window.setTime(x), f / 30);
      await page.screenshot({ path: `${outDir}/f${String(f).padStart(4, '0')}.png`, omitBackground: true });
    }
  }
  await browser.close();
})();
