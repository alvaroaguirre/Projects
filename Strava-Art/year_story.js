// Render out/year/spec.json (from year_story.py) to transparent PNG frames.
// Usage: node year_story.js  -> out/year/frames/f0000.png ...
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const OUTLINE = 'stroke="rgba(0,0,0,0.55)" paint-order="stroke" stroke-linejoin="round"';

function itemSvg(it, i, color) {
  let s = `<g id="g${i}" style="display:none">` +
    `<path id="p${i}" d="${it.d}" pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="1" fill="none" ` +
    `stroke="${color}" stroke-width="${it.w}" stroke-linejoin="round" stroke-linecap="round" style="filter:drop-shadow(0 0 2.5px rgba(0,0,0,0.55))"/>` +
    `<g id="t${i}" opacity="0">`;
  if (it.big) {
    for (const t of it.texts) {
      s += `<text x="${it.tx.toFixed(1)}" y="${t.y.toFixed(1)}" text-anchor="${it.anchor}" font-size="${t.size}" ` +
        `font-weight="${t.weight}" fill="${t.fill || '#fff'}" letter-spacing="${t.ls || 0}" ` +
        `${OUTLINE} stroke-width="${(t.size * 0.12).toFixed(1)}">${esc(t.t)}</text>`;
    }
  } else {
    let y = it.ty;
    it.lines.forEach((t, k) => {
      if (k > 0) y += it.sizes[k] * 1.1;
      s += `<text x="${it.cx.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle" font-size="${it.sizes[k].toFixed(1)}" ` +
        `font-weight="${it.weights[k]}" fill="#fff" ${OUTLINE} stroke-width="${(it.sizes[k] * 0.16).toFixed(1)}">${esc(t)}</text>`;
    });
  }
  return s + '</g></g>';
}

(async () => {
  const outDir = path.join(__dirname, 'out', 'year');
  const spec = JSON.parse(fs.readFileSync(path.join(outDir, 'spec.json'), 'utf8'));
  const dir = path.join(outDir, 'frames');
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });

  const body = spec.items.map((it, i) => itemSvg(it, i, spec.color)).join('');
  const html = `<html><body style="margin:0;background:transparent">` +
    `<svg xmlns="http://www.w3.org/2000/svg" width="${spec.width}" height="${spec.height}" ` +
    `font-family="Helvetica Neue, Helvetica, Arial, sans-serif">${body}</svg></body></html>`;

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: spec.width, height: spec.height } });
  await page.setContent(html);
  await page.evaluate(items => { window.ITEMS = items; }, spec.items);
  const n = Math.round(spec.duration * spec.fps);
  for (let f = 0; f < n; f++) {
    const t = f / spec.fps;
    await page.evaluate(({ t, draw, fade }) => {
      const clamp = v => Math.min(1, Math.max(0, v));
      window.ITEMS.forEach((it, i) => {
        const g = document.getElementById('g' + i);
        if (t < it.t0 || t >= it.t1) { g.style.display = 'none'; return; }
        g.style.display = '';
        const d = it.big ? draw * 1.6 : draw;
        const p = clamp((t - it.t0) / d);
        const e = 1 - Math.pow(1 - p, 3);                       // ease-out draw
        const out = clamp((it.t1 - t) / fade);                  // 1 -> 0 over the last `fade` s
        const pop = it.big ? 1 : 0.85 + 0.15 * clamp((t - it.t0) / 0.2);
        g.setAttribute('opacity', out.toFixed(3));
        g.setAttribute('transform', pop < 1 ?
          `translate(${it.cx} ${it.ty - 60}) scale(${pop.toFixed(3)}) translate(${-it.cx} ${-(it.ty - 60)})` : '');
        document.getElementById('p' + i).setAttribute('stroke-dashoffset', (1 - e).toFixed(4));
        const tp = clamp((t - it.t0 - d * 0.35) / (d * 0.5));
        document.getElementById('t' + i).setAttribute('opacity', tp.toFixed(3));
      });
    }, { t, draw: spec.draw, fade: spec.fade });
    await page.screenshot({ path: path.join(dir, `f${String(f).padStart(4, '0')}.png`), omitBackground: true });
  }
  await browser.close();
  console.log(`${n} transparent frames -> ${dir}`);
})();
