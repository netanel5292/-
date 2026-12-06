'use strict';
/* Jiu-jitsu competition explainer: deterministic animation, renderAt(t) draws the frame for time t (seconds). */
const FPS = 30;
const $ = s => document.querySelector(s);
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const prog = (t, t0, d) => clamp((t - t0) / d);
const lerp = (a, b, u) => a + (b - a) * u;
const E = {
  lin: t => t, io: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
  out: t => 1 - Math.pow(1 - t, 3), in: t => t * t,
  back: t => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
};
const ICON = {
  g: '<svg viewBox="0 0 24 24"><path d="M5 12.8l4.4 4.4L19 7.4" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  r: '<svg viewBox="0 0 24 24"><path d="M6.2 6.2l11.6 11.6M17.8 6.2 6.2 17.8" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round"/></svg>',
};

/* ---------- stick figure ---------- */
const D = { shin: 75, thigh: 75, torso: 100, uarm: 50, farm: 50, headR: 25, lw: 15 };
function ik(root, target, l1, l2, bend) {
  let dx = target[0] - root[0], dy = target[1] - root[1];
  let d = Math.hypot(dx, dy);
  const maxd = l1 + l2 - 0.5;
  if (d > maxd) { dx *= maxd / d; dy *= maxd / d; d = maxd; }
  if (d < 1e-3) { dx = 1e-3; dy = 0; d = 1e-3; }
  const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d);
  const h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  const ux = dx / d, uy = dy / d;
  return { j: [root[0] + ux * a - uy * h * bend, root[1] + uy * a + ux * h * bend], e: [root[0] + dx, root[1] + dy] };
}
// pose: face +1 looks right, -1 looks left. Default bends: knees forward, elbows back/down.
function p(face, hip, neck, hL, hR, fL, fR, o = {}) {
  return { hip, neck, hL, hR, fL, fR,
    eL: o.eL ?? -face, eR: o.eR ?? -face, kL: o.kL ?? face, kR: o.kR ?? face, hd: o.hd ?? 0, hnd: o.hnd ?? null };
}
const standR = (x, o = {}) => p(1, [x, 140], [x + 14, 238], [x + 62, 205], [x + 50, 186], [x + 38, 0], [x - 36, 0], o);
const standL = (x, o = {}) => p(-1, [x, 140], [x - 14, 238], [x - 62, 205], [x - 50, 186], [x - 38, 0], [x + 36, 0], o);
const relaxR = (x) => p(1, [x, 142], [x + 4, 241], [x - 6, 150], [x + 14, 150], [x + 20, 0], [x - 20, 0]);
const relaxL = (x) => p(-1, [x, 142], [x - 4, 241], [x + 6, 150], [x - 14, 150], [x - 20, 0], [x + 20, 0]);
function lerpPose(a, b, u) {
  const o = {};
  for (const k of ['hip', 'neck', 'hL', 'hR', 'fL', 'fR']) o[k] = [lerp(a[k][0], b[k][0], u), lerp(a[k][1], b[k][1], u)];
  for (const k of ['eL', 'eR', 'kL', 'kR', 'hd']) o[k] = lerp(a[k], b[k], u);
  o.hnd = (a.hnd == null || b.hnd == null) ? (u < .5 ? a.hnd : b.hnd) : lerp(a.hnd, b.hnd, u);
  return o;
}
function xform(q, dx = 0, flip = false) {
  const f = flip ? -1 : 1, m = a => [a[0] * f + dx, a[1]];
  return { hip: m(q.hip), neck: m(q.neck), hL: m(q.hL), hR: m(q.hR), fL: m(q.fL), fR: m(q.fR),
    eL: q.eL * f, eR: q.eR * f, kL: q.kL * f, kR: q.kR * f, hd: q.hd * f, hnd: q.hnd == null ? null : (flip ? 180 - q.hnd : q.hnd) };
}
function solve(q) {
  const hip = q.hip; let dx = q.neck[0] - hip[0], dy = q.neck[1] - hip[1]; const d = Math.hypot(dx, dy) || 1;
  const ux = dx / d, uy = dy / d;
  const neck = [hip[0] + ux * D.torso, hip[1] + uy * D.torso];
  const sh = [hip[0] + ux * (D.torso - 9), hip[1] + uy * (D.torso - 9)];
  const ang = Math.atan2(uy, ux) + (q.hd || 0) * Math.PI / 180;
  const head = [neck[0] + Math.cos(ang) * (D.headR + 5), neck[1] + Math.sin(ang) * (D.headR + 5)];
  const aL = ik(sh, q.hL, D.uarm, D.farm, q.eL), aR = ik(sh, q.hR, D.uarm, D.farm, q.eR);
  const lL = ik(hip, q.fL, D.thigh, D.shin, q.kL), lR = ik(hip, q.fR, D.thigh, D.shin, q.kR);
  return { hip, neck, sh, head, eL: aL.j, hL: aL.e, eR: aR.j, hR: aR.e, kL: lL.j, fL: lL.e, kR: lR.j, fR: lR.e, hnd: q.hnd };
}
const STY = {
  A: { body: '#ffffff', far: '#c9d4e6', ol: '#0b1b3a', belt: '#0b1b3a' },
  B: { body: '#2f80ff', far: '#1d55bd', ol: '#0b1b3a', belt: '#0b1b3a' },
  R: { body: '#3b4358', far: '#2a3042', ol: '#12182a', belt: '#ffc531' },
};
function drawFig(ctx, J, T, sty, part) {
  const P = q => [T.ox + q[0] * T.s, T.oy - q[1] * T.s];
  const lw = D.lw * T.s, ol = 3.6 * T.s;
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  const line = (pts, col, w = lw) => {
    ctx.beginPath(); pts.forEach((q, i) => { const [x, y] = P(q); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.strokeStyle = sty.ol; ctx.lineWidth = w + ol * 2; ctx.stroke();
    ctx.strokeStyle = col; ctx.lineWidth = w; ctx.stroke();
  };
  if (part !== 'front') { line([J.hip, J.kL, J.fL], sty.far); line([J.sh, J.eL, J.hL], sty.far); }
  if (part !== 'back') {
    line([J.hip, J.neck], sty.body, lw * 1.12);
    const [hx, hy] = P(J.head), r = D.headR * T.s;
    ctx.beginPath(); ctx.arc(hx, hy, r + ol, 0, 7); ctx.fillStyle = sty.ol; ctx.fill();
    ctx.beginPath(); ctx.arc(hx, hy, r, 0, 7); ctx.fillStyle = sty.body; ctx.fill();
    // belt: short band across the waist
    const tx = J.neck[0] - J.hip[0], ty = J.neck[1] - J.hip[1], tl = Math.hypot(tx, ty) || 1, ux = tx / tl, uy = ty / tl;
    const bc = [J.hip[0] + ux * 13, J.hip[1] + uy * 13];
    const b1 = P([bc[0] - uy * 9.5, bc[1] + ux * 9.5]), b2 = P([bc[0] + uy * 9.5, bc[1] - ux * 9.5]);
    ctx.beginPath(); ctx.moveTo(b1[0], b1[1]); ctx.lineTo(b2[0], b2[1]); ctx.lineCap = 'butt'; ctx.strokeStyle = sty.belt; ctx.lineWidth = 6.5 * T.s; ctx.stroke(); ctx.lineCap = 'round';
    line([J.hip, J.kR, J.fR], sty.body); line([J.sh, J.eR, J.hR], sty.body);
    if (J.hnd != null) { // visible hand segment (wrist lock)
      const a = J.hnd * Math.PI / 180; line([J.hR, [J.hR[0] + Math.cos(a) * 24, J.hR[1] + Math.sin(a) * 24]], sty.body, lw * .9);
    }
  }
}

/* ---------- content ---------- */
const CATS = [
  { lbl: 'נוער', sl: 'עד גיל 18', dots: '<span class="tag">18-</span>' },
  { lbl: 'חגורה לבנה', sl: '', dots: '<span class="dot" style="background:#fff"></span>' },
  { lbl: 'כחולה / סגולה', sl: 'בגי', dots: '<span class="dot" style="background:#2f6fe8"></span><span class="dot" style="background:#8a3fd1"></span>' },
  { lbl: 'נו-גי', sl: '+ חומה / שחורה', dots: '<span class="tag">NO-GI</span><span class="dot" style="background:#7a4a22"></span><span class="dot" style="background:#111"></span>' },
];
function verdictInfo(v) {
  switch (v) {
    case 'LLLL': return { kind: 'ok', pills: [['g', 'מותר לכולם']] };
    case 'ILLL': return { kind: 'mix', pills: [['r', 'אסור לנוער (עד גיל 18)'], ['g', 'מותר לבוגרים – בכל החגורות']] };
    case 'IILL': return { kind: 'mix', pills: [['r', 'אסור לנוער ולחגורה לבנה'], ['g', 'מותר מחגורה כחולה ומעלה']] };
    case 'IIIL': return { kind: 'mix', pills: [['r', 'אסור לנוער, ללבנה ולכחולה/סגולה בגי'], ['g', 'מותר בנו-גי ולחומה/שחורה']] };
    case 'IIIN': return { kind: 'mix', pills: [['r', 'אסור בגי, לנוער ולחגורה לבנה'], ['g', 'מותר רק בנו-גי']] };
    case 'IIII': return { kind: 'no', pills: [['r', 'אסור לכולם']] };
  }
}

const SCN = [
  { he: 'הפלת רגל אחת – ראש בחוץ', en: 'Head Outside Single Leg Takedown', v: 'LLLL', dur: 3.4, tv: 1.45, dx: -75,
    keys: [
      { t: 0, A: standR(-170), B: standL(120), order: 'AB' },
      { t: .5, A: p(1, [-10, 95], [72, 150], [92, 78], [98, 66], [45, 0], [-112, 0]), B: p(-1, [125, 140], [130, 238], [70, 165], [80, 150], [84, 0], [160, 0]), order: 'BA' },
      { t: 1.0, A: p(1, [18, 130], [60, 221], [98, 140], [104, 128], [58, 0], [-42, 0]), B: p(-1, [168, 140], [195, 236], [125, 220], [255, 250], [70, 72], [178, 0]), order: 'BA' },
      { t: 1.5, A: p(1, [42, 125], [98, 208], [108, 130], [104, 120], [88, 0], [-10, 0]), B: p(1, [205, 22], [303, 30], [262, 72], [244, 62], [104, 128], [150, 10], { kL: 1, kR: -1 }), order: 'BA', ease: 'in' },
    ] },
  { he: 'בריח יד – ארמבר', en: 'Arm Locks', v: 'LLLL', dur: 3.4, tv: 1.4, dx: 35,
    keys: [
      { t: 0, A: p(-1, [50, 62], [35, 160], [14, 100], [4, 104], [75, 6], [81, 6]), B: p(1, [90, 16], [-10, 16], [50, 5], [6, 100], [190, 0], [178, 0]), order: 'BA' },
      { t: .75, A: p(1, [-70, 22], [-158, 70], [-80, 74], [-84, 80], [30, 44], [56, 30]), B: p(1, [90, 16], [-10, 16], [50, 5], [-82, 74], [190, 0], [178, 0]), order: 'ABA' },
      { t: 1.25, A: p(1, [-70, 34], [-164, 58], [-86, 78], [-90, 84], [32, 46], [58, 32]), B: p(1, [90, 16], [-8, 18], [52, 5], [-88, 78], [190, 0], [178, 0]), order: 'ABA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'eR', t0: 1.0 }], tap: { who: 'B', limb: 'hL', t0: 1.55, n: 4, f: 5, d: [0, 16], lab: [110, 95] } },
  { he: 'חניקת משולש – עם משיכת ראש', en: 'Triangle Choke (pulling head)', v: 'LLLL', dur: 3.4, tv: 1.4, dx: 0,
    keys: [
      { t: 0, A: p(1, [-40, 22], [-138, 26], [-10, 120], [-25, 100], [72, 108], [76, 98]), B: p(-1, [40, 72], [22, 170], [-30, 62], [-40, 52], [80, 6], [86, 6]), order: 'BA' },
      { t: .8, A: p(1, [-50, 30], [-148, 18], [12, 94], [16, 90], [35, 100], [50, 50], { kL: -1 }), B: p(-1, [135, 82], [37, 66], [-70, 45], [45, 3], [200, 6], [205, 6]), order: 'BA' },
      { t: 1.3, A: p(1, [-50, 37], [-148, 16], [10, 88], [14, 84], [33, 96], [48, 48], { kL: -1 }), B: p(-1, [135, 80], [36, 61], [-72, 42], [45, 3], [200, 6], [205, 6]), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'neck', t0: 1.0 }], tap: { who: 'B', limb: 'hR', t0: 1.55, n: 4, f: 5, d: [0, 16], lab: [120, 150] } },
  { he: 'חניקה מהגב', en: 'Rear Naked Choke', v: 'LLLL', dur: 3.4, tv: 1.4, dx: 0,
    keys: [
      { t: 0, A: p(1, [-42, 22], [-44, 122], [22, 72], [28, 96], [78, 22], [88, 30]), B: p(1, [20, 20], [10, 119], [34, 112], [30, 122], [138, 4], [150, 4]), order: 'BA' },
      { t: .7, A: p(1, [-42, 22], [-52, 121], [-12, 172], [-48, 150], [78, 22], [88, 30]), B: p(1, [20, 20], [2, 118], [20, 128], [24, 120], [138, 4], [150, 4]), order: 'BA' },
      { t: 1.25, A: p(1, [-42, 22], [-72, 117], [-34, 166], [-70, 147], [78, 22], [88, 30]), B: p(1, [20, 20], [-20, 112], [2, 124], [4, 118], [136, 4], [150, 4]), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'neck', t0: 1.0 }], tap: { who: 'B', limb: 'hR', t0: 1.55, n: 4, f: 5, d: [10, 6], lab: [110, 170] } },
  { he: 'גיליוטינה על הקרקע', en: 'Guillotine Choke (on ground)', v: 'LLLL', dur: 3.4, tv: 1.4, dx: 10,
    keys: [
      { t: 0, A: p(1, [-40, 22], [-138, 26], [-10, 120], [-25, 100], [72, 108], [76, 98]), B: p(-1, [40, 72], [15, 169], [-30, 62], [-40, 52], [80, 6], [86, 6]), order: 'BA' },
      { t: .7, A: p(1, [-30, 22], [-78, 110], [-30, 118], [-22, 104], [80, 104], [84, 94], { eL: 1, eR: 1 }), B: p(-1, [45, 74], [-40, 126], [-50, 40], [-40, 30], [85, 6], [91, 6]), order: 'BA' },
      { t: 1.3, A: p(1, [-25, 24], [-118, 60], [-58, 44], [-52, 50], [95, 105], [92, 95], { eL: 1, eR: 1 }), B: p(-1, [50, 78], [-48, 62], [-20, 4], [0, 4], [125, 6], [131, 6]), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'neck', t0: 1.0 }], tap: { who: 'B', limb: 'hR', t0: 1.55, n: 4, f: 5, d: [0, 16], lab: [120, 160] } },
  { he: 'גיליוטינה בעמידה', en: 'Guillotine Choke (standing)', v: 'ILLL', dur: 4.0, tv: 1.35, dx: 0,
    keys: [
      { t: 0, A: standR(-150), B: standL(130), order: 'AB' },
      { t: .6, A: p(1, [-50, 135], [-45, 235], [-2, 168], [-6, 160], [-18, 0], [-92, 0], { eL: 1, eR: 1 }), B: p(-1, [95, 120], [0, 150], [-40, 90], [-30, 100], [60, 0], [140, 0]), order: 'BA' },
      { t: 1.2, A: p(1, [-45, 140], [-66, 238], [-16, 188], [-20, 180], [-12, 0], [-88, 0], { eL: 1, eR: 1 }), B: p(-1, [88, 158], [-10, 178], [-34, 140], [-28, 150], [75, 0], [132, 0]), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'neck', t0: 1.0 }] },
  { he: 'בריח קרסול ישר', en: 'Straight Ankle Lock', v: 'ILLL', dur: 4.0, tv: 1.4, dx: 0,
    keys: [
      { t: 0, A: p(1, [-30, 22], [-52, 120], [-30, 84], [-24, 76], [105, 10], [62, 40]), B: p(-1, [72, 22], [110, 114], [150, 5], [138, 5], [10, 0], [-44, 78]), order: 'BA' },
      { t: .8, A: p(1, [-30, 24], [-110, 84], [-66, 70], [-62, 64], [105, 10], [62, 40]), B: p(-1, [70, 22], [112, 112], [152, 5], [140, 5], [10, 0], [-78, 66]), order: 'BA' },
      { t: 1.3, A: p(1, [-30, 34], [-118, 74], [-72, 66], [-68, 60], [105, 10], [62, 44]), B: p(-1, [68, 22], [124, 104], [160, 5], [148, 5], [10, 0], [-82, 64]), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'fR', t0: 1.0 }] },
  { he: 'בריח שורש כף היד', en: 'Wrist Lock', v: 'ILLL', dur: 4.0, tv: 1.4, dx: 60,
    keys: [
      { t: 0, A: standR(-120), B: standL(95, { hnd: 180 }), order: 'AB' },
      { t: .6, A: p(1, [-105, 140], [-88, 238], [-18, 196], [-14, 186], [-67, 0], [-141, 0]), B: p(-1, [95, 140], [80, 238], [30, 190], [-10, 192], [57, 0], [131, 0], { hnd: 185 }), order: 'BA' },
      { t: 1.2, A: p(1, [-95, 132], [-66, 228], [-12, 160], [-6, 152], [-55, 0], [-135, 0]), B: p(-1, [100, 112], [78, 209], [40, 150], [-2, 156], [60, 0], [140, 0], { hnd: 80 }), order: 'BA' },
    ],
    fx: [{ type: 'zoom', who: 'B', joint: 'hR', t0: .5, c: [304, 122], r: 98 }, { type: 'focus', who: 'B', joint: 'hR', t0: 1.0 }] },
  { he: 'בריח ברך', en: 'Knee Bar', v: 'IILL', dur: 4.0, tv: 1.4, dx: 0, flip: true,
    keys: [
      { t: 0, A: p(1, [5, 24], [-10, 122], [20, 112], [26, 98], [118, 30], [128, 46]), B: p(-1, [80, 24], [178, 24], [150, 5], [140, 60], [30, 0], [-8, 160]), order: 'ABA' },
      { t: .8, A: p(1, [5, 30], [-80, 82], [-44, 100], [-48, 92], [118, 30], [128, 46]), B: p(-1, [80, 24], [178, 24], [150, 5], [140, 60], [30, 0], [-50, 96]), order: 'ABA' },
      { t: 1.3, A: p(1, [5, 40], [-88, 72], [-50, 92], [-54, 84], [118, 32], [128, 48]), B: p(-1, [80, 26], [176, 34], [150, 5], [150, 70], [30, 0], [-58, 86]), order: 'ABA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'kR', t0: 1.0 }] },
  { he: 'התקפה בקפיצה', en: 'Jumping Attacks', v: 'IILL', dur: 4.0, tv: 1.25, dx: -10,
    keys: [
      { t: 0, A: standR(-150), B: standL(110), order: 'AB' },
      { t: .45, A: p(1, [-60, 108], [-28, 203], [36, 214], [30, 196], [-18, 0], [-96, 0]), B: standL(110), order: 'AB' },
      { t: .95, A: p(1, [52, 172], [-26, 234], [66, 238], [58, 226], [150, 150], [158, 214], { kL: -1, kR: 1 }), B: p(-1, [118, 132], [96, 229], [40, 186], [58, 172], [80, 0], [152, 0]), order: 'BA' },
      { t: 1.5, A: p(1, [30, 88], [-62, 48], [52, 150], [46, 140], [128, 108], [122, 168], { kL: -1, kR: 1 }), B: p(-1, [122, 100], [42, 160], [10, 60], [20, 50], [100, 0], [162, 0]), order: 'BA', ease: 'in' },
    ],
    fx: [{ type: 'swoosh', t0: .6, dur: .5, arcs: [[-40, 60, 120, -2.4, -1.3], [-40, 60, 150, -2.3, -1.4]] }] },
  { he: 'מנוף צוואר / עמוד שדרה', en: 'Neck / Spinal Crank', v: 'IIIL', dur: 4.2, tv: 1.4, dx: 30,
    keys: [
      { t: 0, A: p(-1, [55, 72], [32, 169], [-40, 60], [-50, 50], [95, 6], [101, 6]), B: p(1, [-20, 22], [-118, 24], [-40, 110], [-30, 100], [92, 104], [96, 94]), order: 'BA' },
      { t: .7, A: p(-1, [55, 72], [-36, 122], [-140, 50], [-146, 56], [95, 6], [101, 6]), B: p(1, [-20, 22], [-118, 26], [-40, 90], [-30, 80], [92, 104], [96, 94]), order: 'BA' },
      { t: 1.3, A: p(-1, [55, 74], [-40, 126], [-128, 84], [-134, 90], [95, 6], [101, 6]), B: p(1, [-20, 22], [-116, 40], [-40, 90], [-30, 80], [92, 104], [96, 94], { hd: -70 }), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'neck', t0: 1.0, col: '#e5383b' }] },
  { he: 'הפלת מספריים', en: 'Scissor Takedown', v: 'IIIN', dur: 4.2, tv: 1.35, dx: -40,
    keys: [
      { t: 0, A: standR(-150), B: standL(110), order: 'AB' },
      { t: .5, A: p(1, [10, 105], [-88, 88], [-100, 0], [-10, 150], [150, 42], [150, 150], { eL: 1 }), B: p(-1, [115, 138], [122, 237], [60, 200], [70, 180], [78, 0], [150, 0]), order: 'ABA' },
      { t: .95, A: p(1, [20, 62], [-78, 46], [-90, 0], [-20, 90], [160, 26], [165, 96]), B: p(-1, [152, 86], [236, 138], [270, 200], [200, 212], [118, 30], [92, 12]), order: 'ABA' },
      { t: 1.4, A: p(1, [20, 26], [-78, 32], [-100, 5], [-30, 70], [150, 8], [165, 46]), B: p(1, [165, 22], [263, 26], [290, 80], [230, 70], [92, 60], [110, 20]), order: 'ABA', ease: 'in' },
    ] },
  { he: 'בריח עקב – היל הוק', en: 'Heel Hook', v: 'IIIN', dur: 4.2, tv: 1.4, dx: 0, flip: true,
    keys: [
      { t: 0, A: p(1, [-30, 22], [-50, 120], [-22, 72], [-28, 64], [75, 10], [85, 55]), B: p(-1, [70, 22], [104, 116], [150, 5], [138, 5], [20, 0], [-25, 60]), order: 'BA' },
      { t: .8, A: p(1, [-30, 26], [-125, 56], [-46, 62], [-50, 56], [75, 10], [85, 55]), B: p(-1, [62, 22], [100, 114], [146, 5], [134, 5], [20, 0], [-50, 52]), order: 'BA' },
      { t: 1.3, A: p(1, [-30, 30], [-128, 44], [-52, 48], [-56, 42], [75, 10], [85, 55]), B: p(-1, [60, 22], [112, 106], [152, 5], [140, 5], [20, 0], [-55, 40]), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'kR', t0: 1.0 }, { type: 'rot', who: 'B', joint: 'fR', t0: 1.0 }] },
  { he: 'תפיסת גרון בידיים', en: 'One & Two-Hand Attacks to Trachea', v: 'IIII', dur: 3.6, tv: 1.2, dx: -40,
    keys: [
      { t: 0, A: standR(-120), B: standL(100), order: 'AB' },
      { t: .55, A: p(1, [28, 140], [50, 238], [138, 242], [140, 236], [66, 0], [-12, 0]), B: p(-1, [135, 138], [152, 236], [118, 238], [114, 230], [105, 0], [178, 0]), order: 'BA' },
      { t: 1.1, A: p(1, [44, 138], [72, 234], [166, 240], [168, 234], [82, 0], [0, 0]), B: p(-1, [160, 132], [186, 229], [142, 234], [138, 226], [132, 0], [210, 0]), order: 'BA' },
    ],
    fx: [{ type: 'focus', who: 'B', joint: 'neck', t0: .8, col: '#e5383b' }] },
  { he: 'סלאם – הטחה למזרן', en: 'Slam', v: 'IIII', dur: 3.6, tv: 1.45, dx: 0, still: true,
    keys: [
      { t: 0, A: p(1, [-60, 72], [10, 140], [40, 80], [50, 70], [-100, 6], [-106, 6]), B: p(-1, [-15, 24], [80, 55], [15, 130], [20, 122], [-112, 100], [-108, 90]), order: 'AB' },
      { t: .7, A: p(1, [-50, 135], [-20, 230], [40, 185], [30, 175], [-10, 0], [-90, 0]), B: p(-1, [-15, 160], [75, 195], [-15, 232], [-12, 224], [-120, 165], [-116, 150]), order: 'AB' },
      { t: 1.15, A: p(1, [-50, 142], [-36, 241], [42, 236], [32, 226], [-10, 0], [-90, 0]), B: p(-1, [-12, 208], [84, 236], [-22, 250], [-18, 244], [-118, 205], [-114, 190]), order: 'AB' },
      { t: 1.42, A: p(1, [-45, 98], [38, 48], [60, 30], [50, 30], [-20, 0], [-92, 0]), B: p(-1, [30, 20], [128, 18], [150, 60], [90, 60], [-45, 112], [-38, 96]), order: 'AB', ease: 'in' },
    ],
    fx: [{ type: 'impact', at: [80, 6], t0: 1.42 }] },
];

/* ---------- timeline ---------- */
const INTRO = 6.0, OUTRO = 5.5;
let SEG = [], TOTAL = 0, AUDIO = [];
function buildTimeline() {
  SEG = []; AUDIO = []; let t = 0;
  SEG.push({ type: 'intro', t0: 0, dur: INTRO }); t += INTRO;
  AUDIO.push({ t: 0.05, type: 'intro' }, { t: 4.45, type: 'whistle' });
  SCN.forEach((sc, i) => {
    SEG.push({ type: 'sc', i, sc, t0: t, dur: sc.dur });
    AUDIO.push({ t: t + 0.02, type: 'whoosh' });
    AUDIO.push({ t: t + sc.tv, type: verdictInfo(sc.v).kind });
    if (sc.tap) for (let k = 0; k < sc.tap.n; k++) AUDIO.push({ t: t + sc.tap.t0 + (k + .5) / sc.tap.f, type: 'tap' });
    (sc.fx || []).forEach(f => { if (f.type === 'impact') AUDIO.push({ t: t + f.t0, type: 'slam' }); });
    t += sc.dur;
  });
  SEG.push({ type: 'outro', t0: t, dur: OUTRO });
  AUDIO.push({ t: t + 0.05, type: 'whoosh' }, { t: t + 1.5, type: 'final' });
  t += OUTRO; TOTAL = t;
}

/* ---------- scene drawing ---------- */
const cv = $('#scene'), ctx = cv.getContext('2d');
const SW = 1080, SH = 700, FLOOR = 560, SS = 1.3, CX = 540;
const TF = { ox: CX, oy: FLOOR, s: SS };
const REFX = -340, TR = (xo = 0) => ({ ox: CX + (REFX + xo) * SS, oy: FLOOR - 58, s: SS * 0.8 });
let bg = null; const logo = $('#logoImg');
function rr(c, x, y, w, h, r) { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
function buildBG() {
  bg = document.createElement('canvas'); bg.width = SW; bg.height = SH; const c = bg.getContext('2d');
  let g = c.createLinearGradient(0, 0, 0, 470); g.addColorStop(0, '#f2f6fd'); g.addColorStop(1, '#cddbf1'); c.fillStyle = g; c.fillRect(0, 0, SW, 476);
  // crowd silhouettes
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let row = 0; row < 3; row++) {
    const y = 362 + row * 32, col = ['#c2d2ec', '#b6c8e6', '#a9bde0'][row];
    for (let x = -20 + row * 17; x < SW + 30; x += 52) {
      const jx = x + rnd() * 14, jy = y + rnd() * 8; c.fillStyle = col;
      c.beginPath(); c.arc(jx, jy, 16, 0, 7); c.fill(); rr(c, jx - 23, jy + 14, 46, 80, 18); c.fill();
    }
  }
  // barrier
  c.fillStyle = '#16306a'; c.fillRect(0, 444, SW, 34); c.fillStyle = '#7fc4ff'; c.fillRect(0, 444, SW, 4);
  // floor + mat
  c.fillStyle = '#2466d6'; c.fillRect(0, 476, SW, SH - 476);
  const quad = (pts, col) => { c.beginPath(); pts.forEach((q, i) => i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1])); c.closePath(); c.fillStyle = col; c.fill(); };
  const M = [[104, 494], [976, 494], [1062, 686], [18, 686]];
  quad(M, '#f7d35e');
  c.strokeStyle = 'rgba(160,120,10,.22)'; c.lineWidth = 2;
  for (let i = 1; i < 8; i++) { const u = i / 8; c.beginPath(); c.moveTo(lerp(M[0][0], M[1][0], u), M[0][1]); c.lineTo(lerp(M[3][0], M[2][0], u), M[2][1]); c.stroke(); }
  for (const u of [.3, .62]) { const y = lerp(M[0][1], M[2][1], u); c.beginPath(); c.moveTo(lerp(M[0][0], M[3][0], u), y); c.lineTo(lerp(M[1][0], M[2][0], u), y); c.stroke(); }
  // logo banner on the wall
  c.save(); c.shadowColor = 'rgba(10,22,48,.25)'; c.shadowBlur = 18; c.shadowOffsetY = 8; rr(c, 836, 24, 222, 208, 22); c.fillStyle = '#fff'; c.fill(); c.restore();
  if (logo.naturalWidth) { const w = 194, h = w * logo.naturalHeight / logo.naturalWidth; c.drawImage(logo, 836 + (222 - w) / 2, 24 + (208 - h) / 2, w, h); }
}
function shadow(J, T, a = .22) {
  const xs = [J.hip, J.neck, J.fL, J.fR, J.head].map(q => q[0]); const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const hgt = Math.min(J.hip[1], 160);
  ctx.save(); ctx.globalAlpha *= a * (1 - hgt / 400); ctx.fillStyle = '#3a2a00';
  ctx.beginPath(); ctx.ellipse(T.ox + (x0 + x1) / 2 * T.s, T.oy + 6 * T.s, Math.max(46, (x1 - x0) / 2 + 26) * T.s, 13 * T.s, 0, 0, 7); ctx.fill(); ctx.restore();
}
function paddle(J, T, kind, u) { // u: 0..1 pop
  if (u <= 0) return; const P = q => [T.ox + q[0] * T.s, T.oy - q[1] * T.s];
  const h = P(J.hR), c = P([J.hR[0] + 6, J.hR[1] + 78]), r = 44 * T.s * E.back(u);
  ctx.lineCap = 'round'; ctx.strokeStyle = '#12182a'; ctx.lineWidth = 9 * T.s; ctx.beginPath(); ctx.moveTo(h[0], h[1]); ctx.lineTo(c[0], c[1]); ctx.stroke();
  ctx.beginPath(); ctx.arc(c[0], c[1], r + 5, 0, 7); ctx.fillStyle = '#12182a'; ctx.fill();
  if (kind === 'mix') {
    ctx.beginPath(); ctx.arc(c[0], c[1], r, Math.PI / 2, Math.PI * 1.5); ctx.fillStyle = '#e5383b'; ctx.fill();
    ctx.beginPath(); ctx.arc(c[0], c[1], r, -Math.PI / 2, Math.PI / 2); ctx.fillStyle = '#1faa59'; ctx.fill();
  } else { ctx.beginPath(); ctx.arc(c[0], c[1], r, 0, 7); ctx.fillStyle = kind === 'ok' ? '#1faa59' : '#e5383b'; ctx.fill(); }
  ctx.strokeStyle = '#fff'; ctx.lineWidth = 7 * T.s * u; ctx.lineJoin = 'round';
  const k = r / 44 / T.s * T.s; // icon scale
  const chk = (cx, s) => { ctx.beginPath(); ctx.moveTo(cx - 13 * s, c[1] + 1 * s); ctx.lineTo(cx - 3 * s, c[1] + 11 * s); ctx.lineTo(cx + 14 * s, c[1] - 10 * s); ctx.stroke(); };
  const crs = (cx, s) => { ctx.beginPath(); ctx.moveTo(cx - 11 * s, c[1] - 11 * s); ctx.lineTo(cx + 11 * s, c[1] + 11 * s); ctx.moveTo(cx + 11 * s, c[1] - 11 * s); ctx.lineTo(cx - 11 * s, c[1] + 11 * s); ctx.stroke(); };
  if (kind === 'ok') chk(c[0], k * 1.5); else if (kind === 'no') crs(c[0], k * 1.45);
  else { ctx.lineWidth = 5.5 * T.s * u; crs(c[0] - r * .46, k * .72); chk(c[0] + r * .46, k * .72); }
}
function label(text, x, y, col, size = 46, rot = 0, a = 1) {
  ctx.save(); ctx.globalAlpha *= a; ctx.translate(x, y); ctx.rotate(rot); ctx.font = `900 ${size}px Rubik`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.direction = 'rtl';
  ctx.lineJoin = 'round'; ctx.strokeStyle = '#fff'; ctx.lineWidth = size * .28; ctx.strokeText(text, 0, 0); ctx.fillStyle = col; ctx.fillText(text, 0, 0); ctx.restore();
}
function refPose(kind, u) { // kind: 'watch' | 'ok' | 'mix' | 'no'
  const watch = p(1, [0, 134], [20, 230], [26, 150], [36, 146], [26, 0], [-24, 0]);
  if (kind === 'watch' || u <= 0) return watch;
  const up = kind === 'no'
    ? p(1, [22, 138], [34, 236], [128, 232], [42, 318], [58, 0], [-22, 0])
    : p(1, [0, 141], [4, 240], [-8, 150], [22, 322], [22, 0], [-22, 0]);
  return lerpPose(watch, up, E.out(u));
}
function drawRef(pose, xo, pad, padU, alpha = 1) {
  const T = TR(xo), J = solve(pose);
  ctx.save(); ctx.globalAlpha = alpha; shadow(J, T, .18);
  drawFig(ctx, J, T, STY.R, 'all'); if (pad) paddle(J, T, pad, padU); ctx.restore();
  return { J, T };
}
function jointPx(J, name) { const q = J[name]; return [TF.ox + q[0] * TF.s, TF.oy - q[1] * TF.s]; }
function focusRing(pt, tau, col) {
  const a = clamp(tau / .2), pul = Math.sin(tau * Math.PI * 2 * 2.4);
  const r = (31 + 5 * pul) * SS; ctx.save(); ctx.globalAlpha *= a;
  ctx.strokeStyle = '#fff'; ctx.lineWidth = 10; ctx.beginPath(); ctx.arc(pt[0], pt[1], r, 0, 7); ctx.stroke();
  ctx.strokeStyle = col; ctx.lineWidth = 6; ctx.setLineDash([15, 8]); ctx.lineDashOffset = -tau * 40; ctx.beginPath(); ctx.arc(pt[0], pt[1], r, 0, 7); ctx.stroke();
  ctx.restore();
}
function burst(pt, tau) {
  const u = clamp(tau / .5); if (u >= 1) return; const R = lerp(40, 150, E.out(u)); ctx.save(); ctx.globalAlpha *= 1 - u * u; ctx.translate(pt[0], pt[1]);
  ctx.beginPath(); for (let i = 0; i < 20; i++) { const a = i / 20 * Math.PI * 2, r = i % 2 ? R : R * .55; ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r * .6); } ctx.closePath();
  ctx.fillStyle = '#ffec3d'; ctx.strokeStyle = '#e5383b'; ctx.lineWidth = 7; ctx.fill(); ctx.stroke(); ctx.restore();
}
function evalKeys(sc, lt) {
  const K = sc.keys; let i = 0; while (i < K.length - 1 && lt >= K[i + 1].t) i++;
  let A, B, order;
  if (i >= K.length - 1) { A = K[i].A; B = K[i].B; order = K[i].order; }
  else { const k0 = K[i], k1 = K[i + 1], u = (E[k1.ease] || E.io)(prog(lt, k0.t, k1.t - k0.t)); A = lerpPose(k0.A, k1.A, u); B = lerpPose(k0.B, k1.B, u); order = u > (k1.sw ?? .35) ? k1.order : k0.order; }
  A = lerpPose(A, A, 0); B = lerpPose(B, B, 0);
  const tgt = { A, B };
  { const tau = lt - K[K.length - 1].t; if (tau > 0) { const r = clamp(tau / .3), w = Math.sin(tau * 9.4), w2 = Math.sin(tau * 23 + 1);
    A.hip[1] += 2 * w * r; A.neck[1] += 2.4 * w * r; A.neck[0] += 1.2 * w * r; B.neck[1] += 1.6 * Math.sin(tau * 9.4 + 1.2) * r;
    if (!sc.still) { B.fL[0] += 3 * w2 * r; B.hL[0] += 2.5 * w2 * r; B.hL[1] += 2 * Math.cos(tau * 19) * r; } } }
  (sc.osc || []).forEach(o => { const tau = lt - o.t0; if (tau > 0) { const amp = clamp(tau / .3) * Math.sin(tau * Math.PI * 2 * o.f); const q = tgt[o.who][o.key]; q[0] += o.d[0] * amp; q[1] += o.d[1] * amp; } });
  let tapHit = 0;
  if (sc.tap) { const o = sc.tap, tau = lt - o.t0; if (tau > 0 && tau < o.n / o.f) { const s = Math.abs(Math.sin(tau * Math.PI * o.f)); const q = tgt[o.who][o.limb]; q[0] += o.d[0] * s; q[1] += o.d[1] * s; tapHit = 1 - s; } }
  return { A: xform(A, sc.dx || 0, sc.flip), B: xform(B, sc.dx || 0, sc.flip), order, tapHit };
}
function drawFighters(JA, JB, order, alpha = 1) {
  ctx.save(); ctx.globalAlpha = alpha; shadow(JA, TF); shadow(JB, TF);
  const seq = { AB: [['A', 'all'], ['B', 'all']], BA: [['B', 'all'], ['A', 'all']], ABA: [['A', 'back'], ['B', 'all'], ['A', 'front']], BAB: [['B', 'back'], ['A', 'all'], ['B', 'front']] }[order || 'AB'];
  for (const [w, part] of seq) drawFig(ctx, w === 'A' ? JA : JB, TF, STY[w], part);
  ctx.restore();
}
function glow(kind, a) {
  if (a <= 0) return; const col = { ok: '#1faa59', no: '#e5383b', mix: '#ffb020' }[kind];
  ctx.save(); ctx.globalAlpha = a; ctx.strokeStyle = col; ctx.lineWidth = 22; ctx.strokeRect(11, 11, SW - 22, SH - 22);
  const g = ctx.createLinearGradient(0, 0, 0, 120); g.addColorStop(0, col + '66'); g.addColorStop(1, col + '00'); ctx.fillStyle = g; ctx.fillRect(0, 0, SW, 120); ctx.restore();
}

/* ---------- DOM helpers ---------- */
let domKey = null;
function fit(el, max, base) { let s = base; el.style.fontSize = s + 'px'; const w = () => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect().width; }; while (w() > max && s > 30) { s -= 2; el.style.fontSize = s + 'px'; } }
function setChips() { $('#chips').innerHTML = CATS.map((c, i) => `<div class="chip" id="chip${i}"><div class="dots">${c.dots}</div><div class="lbl">${c.lbl}</div><div class="sl">${c.sl}</div><div class="mark"></div></div>`).join(''); }
function pillsHTML(list, big) { return list.map(([c, t], i) => `<div class="pill ${c}${big ? ' big' : ''}" id="pill${i}">${ICON[c] || ''}<span>${t}</span></div>`).join(''); }
function setText(key, count, title, sub, base = 78) {
  if (domKey === key) return false; domKey = key;
  $('#count').textContent = count; $('#count').style.visibility = count ? 'visible' : 'hidden';
  $('#title').innerHTML = title; $('#sub').textContent = sub; fit($('#title'), 1010, base); fit($('#sub'), 1000, 31);
  return true;
}
function tz(a, dy = 0) { const z = $('#titlezone'); z.style.opacity = a; z.style.transform = `translateY(${dy}px)`; }

/* ---------- segments ---------- */
function walkPose(face, x, ph, k = 1) {
  const s = Math.sin(ph), c = Math.cos(ph), st = 44 * k, bob = 3 * Math.abs(c) * k;
  return p(face, [x, 139 + bob], [x + face * 7, 238 + bob], [x - face * s * 30 * k + face * 4, 150], [x + face * s * 30 * k + face * 4, 150],
    [x + face * s * st, Math.max(0, c) * 16 * k], [x - face * s * st, Math.max(0, -c) * 16 * k]);
}
function bowPose(face, x, u) { const a = u * 0.75; return p(face, [x - face * 14 * u, 141], [x - face * 14 * u + face * Math.sin(a) * 100, 141 + Math.cos(a) * 100], [x + face * 20 * u, 150 - 20 * u], [x + face * 30 * u, 150 - 20 * u], [x + face * 20, 0], [x - face * 20, 0]); }
function renderIntro(lt, seg) {
  if (setText('intro', '', 'תחרות ג\'ו-ג\'יטסו', '', 92)) {
    $('#sub').innerHTML = ''; $('#pills').innerHTML = '<div class="pill big" id="pill0" style="background:none;box-shadow:none;font-weight:900"><span>מה <b style="color:#46e08a">מותר</b> ומה <b style="color:#ff5d5f">אסור</b>?</span></div>';
    setChips();
  }
  tz(prog(lt, .1, .4) * (1 - prog(lt, seg.dur - .12, .12)), (1 - E.out(prog(lt, .1, .45))) * 30);
  const pe = $('#pill0'); const pu = E.back(prog(lt, .55, .45)); pe.style.transform = `scale(${pu})`; pe.style.opacity = prog(lt, .55, .2) * (1 - prog(lt, seg.dur - .12, .12));
  const bn = $('#banner'); const pulse = lt > 1.5 && lt < 3.6 ? Math.pow(Math.sin((lt - 1.5) / 2.1 * Math.PI * 3), 2) * .045 : 0; bn.style.transform = `scale(${1 + pulse})`;
  for (let i = 0; i < 4; i++) { const el = $('#chip' + i); const u = E.back(prog(lt, 2.2 + i * .22, .4)); el.className = 'chip'; el.style.transform = `scale(${u})`; el.style.opacity = prog(lt, 2.2 + i * .22, .15); }
  // scene
  ctx.clearRect(0, 0, SW, SH); ctx.drawImage(bg, 0, 0);
  const wEnd = 1.7, wu = prog(lt, 0, wEnd), xA = lerp(-455, -150, E.out(wu) * .5 + wu * .5), ph = wu * 15;
  let A, B;
  if (lt < wEnd) { const k = 1 - prog(lt, wEnd - .3, .3) * .9; A = walkPose(1, xA, ph, k); B = walkPose(-1, -xA, ph + Math.PI, k); }
  else if (lt < 3.3) { const u = Math.sin(prog(lt, 2.0, 1.2) * Math.PI); const s0 = lerpPose(walkPose(1, -150, 15, .1), relaxR(-150), prog(lt, wEnd, .25)); const s1 = lerpPose(walkPose(-1, 150, 15 + Math.PI, .1), relaxL(150), prog(lt, wEnd, .25));
    A = lerpPose(s0, bowPose(1, -150, 1), E.io(u)); B = lerpPose(s1, bowPose(-1, 150, 1), E.io(u)); }
  else { const u = E.io(prog(lt, 3.3, .7)), bob = Math.sin(lt * 9) * 3 * u; A = lerpPose(relaxR(-150), standR(-150), u); B = lerpPose(relaxL(150), standL(150), u); A.hip[1] += bob; A.neck[1] += bob; B.hip[1] -= bob; B.neck[1] -= bob; }
  // referee: chop for "combate"
  const cu = prog(lt, 4.25, .22), cd = prog(lt, 4.47, .16);
  const idle = p(1, [0, 141], [4, 240], [-8, 150], [14, 150], [22, 0], [-22, 0]);
  const raise = p(1, [0, 141], [6, 240], [-8, 150], [64, 318], [24, 0], [-22, 0]), chop = p(1, [8, 137], [22, 234], [-4, 150], [116, 196], [34, 0], [-22, 0]);
  let R = lerpPose(idle, raise, E.out(cu)); if (cd > 0) R = lerpPose(raise, chop, E.in(cd)); if (lt > 5.3) R = lerpPose(chop, refPose('watch'), E.io(prog(lt, 5.3, .5)));
  drawRef(R, 0, null, 0);
  drawFighters(solve(A), solve(B), 'AB', 1 - prog(lt, seg.dur - .12, .12));
  if (lt > 4.5) { const u = E.back(prog(lt, 4.5, .3)), a = 1 - prog(lt, 5.55, .3); label('קומבטה!', CX, 96, '#0b1b3a', 104 * u, -0.05, a); }
  if (lt > 1.9 && lt < 3.2) { const a = prog(lt, 1.9, .2) * (1 - prog(lt, 3.0, .2)); label('קידה', CX, 150, '#1b55c9', 54, 0, a); }
}

function renderScenario(lt, seg) {
  const sc = seg.sc, vi = verdictInfo(sc.v), big = vi.pills.length === 1;
  if (setText('sc' + seg.i, `${seg.i + 1} / ${SCN.length}`, sc.he, sc.en)) { setChips(); $('#pills').innerHTML = `<div class="pill q" id="pillq"><span>מותר או אסור?</span></div>` + pillsHTML(vi.pills, big); }
  const fin = prog(lt, 0, .22), fout = 1 - prog(lt, seg.dur - .1, .1);
  tz(fin * fout, (1 - E.out(fin)) * 26);
  $('#banner').style.transform = 'scale(1)';
  const tv = sc.tv, shown = lt >= tv;
  const q = $('#pillq'); q.style.display = shown ? 'none' : 'flex'; q.style.opacity = prog(lt, .12, .2);
  vi.pills.forEach((_, i) => { const el = $('#pill' + i), u = prog(lt, tv + i * .16, .3); el.style.display = shown ? 'flex' : 'none'; el.style.transform = `scale(${E.back(u)})`; el.style.opacity = clamp(u * 3) * fout; });
  for (let i = 0; i < 4; i++) {
    const el = $('#chip' + i), t1 = tv + .1 + i * .1, on = lt >= t1, c = sc.v[i];
    el.className = 'chip' + (on ? (c === 'I' ? ' r' : ' g') : ''); el.style.opacity = 1;
    el.style.transform = `scale(${on ? lerp(1.16, 1, E.out(prog(lt, t1, .3))) : 1})`;
    el.querySelector('.mark').innerHTML = on ? ICON[c === 'I' ? 'r' : 'g'] : '';
    if (i === 3) el.querySelector('.sl').textContent = (on && c === 'N') ? 'בנו-גי בלבד!' : CATS[3].sl;
  }
  // scene
  const st = evalKeys(sc, lt), JA = solve(st.A), JB = solve(st.B), J = { A: JA, B: JB };
  let shx = 0, shy = 0;
  (sc.fx || []).forEach(f => { if (f.type === 'impact') { const tau = lt - f.t0; if (tau > 0 && tau < .45) { const k = (1 - tau / .45) * 16; shx = Math.sin(tau * 95) * k; shy = Math.cos(tau * 80) * k * .7; } } });
  ctx.clearRect(0, 0, SW, SH); ctx.save(); ctx.translate(shx, shy); ctx.drawImage(bg, 0, 0);
  const pu = prog(lt, tv, .28), kind = vi.kind;
  const rp = refPose(shown ? kind : 'watch', pu); const xo = kind === 'no' ? E.out(pu) * 46 : 0;
  drawRef(rp, xo, shown ? kind : null, pu);
  const fa = Math.min(prog(lt, 0, .12), fout);
  (sc.fx || []).forEach(f => { if (f.type === 'swoosh' && lt > f.t0 && lt < f.t0 + f.dur) { const u = prog(lt, f.t0, f.dur); ctx.save(); ctx.globalAlpha = (1 - u) * .8; ctx.strokeStyle = '#fff'; ctx.lineWidth = 7; ctx.lineCap = 'round';
    f.arcs.forEach(a => { ctx.beginPath(); ctx.arc(CX + (a[0] * (sc.flip ? -1 : 1) + (sc.dx || 0)) * SS, FLOOR - a[1] * SS, a[2] * SS, a[3], a[4]); ctx.stroke(); }); ctx.restore(); } });
  drawFighters(JA, JB, st.order, fa);
  ctx.save(); ctx.globalAlpha = fa;
  (sc.fx || []).forEach(f => {
    const tau = lt - f.t0; if (tau <= 0) return;
    if (f.type === 'focus') focusRing(jointPx(J[f.who], f.joint), tau, f.col || '#ff7a00');
    if (f.type === 'impact') { const pt = [CX + (f.at[0] * (sc.flip ? -1 : 1) + (sc.dx || 0)) * SS, FLOOR - f.at[1] * SS]; burst(pt, tau); if (tau < .9) label('בום!', pt[0] + 10, pt[1] - 120 - tau * 30, '#e5383b', 84 * E.back(clamp(tau / .25)), -.08, 1 - prog(tau, .6, .3)); }
    if (f.type === 'rot') { const pt = jointPx(J[f.who], f.joint), r = 52 * SS, a0 = tau * 3.2; ctx.save(); ctx.globalAlpha *= clamp(tau / .2); ctx.strokeStyle = '#e5383b'; ctx.lineWidth = 9; ctx.lineCap = 'round'; ctx.beginPath(); ctx.arc(pt[0], pt[1], r, a0, a0 + 4.3); ctx.stroke();
      const ae = a0 + 4.3, ex = pt[0] + Math.cos(ae) * r, ey = pt[1] + Math.sin(ae) * r; ctx.translate(ex, ey); ctx.rotate(ae + Math.PI / 2); ctx.fillStyle = '#e5383b'; ctx.beginPath(); ctx.moveTo(16, 0); ctx.lineTo(-12, -17); ctx.lineTo(-12, 17); ctx.closePath(); ctx.fill(); ctx.restore(); }
    if (f.type === 'zoom') drawZoom(f, tau, jointPx(J[f.who], f.joint));
    if (f.type === 'label') label(f.text, CX + ((f.at[0] * (sc.flip ? -1 : 1)) + (sc.dx || 0)) * SS, FLOOR - f.at[1] * SS, f.col || '#0b1b3a', (f.size || 54) * E.back(clamp(tau / .25)), f.rot || 0, 1 - prog(tau, (f.dur || 1.2) - .2, .2));
  });
  if (sc.tap && st.tapHit > .55 && lt > sc.tap.t0) { const pt = jointPx(J[sc.tap.who], sc.tap.limb); ctx.strokeStyle = '#0b1b3a'; ctx.lineWidth = 6; ctx.lineCap = 'round';
    for (const a of [-2.4, -1.57, -.74]) { ctx.beginPath(); ctx.moveTo(pt[0] + Math.cos(a) * 26, pt[1] + Math.sin(a) * 26); ctx.lineTo(pt[0] + Math.cos(a) * 46, pt[1] + Math.sin(a) * 46); ctx.stroke(); } }
  if (sc.tap && lt > sc.tap.t0) { const tau = lt - sc.tap.t0; const at = sc.tap.lab || [0, 120]; label('טאפ!', CX + (at[0] * (sc.flip ? -1 : 1) + (sc.dx || 0)) * SS, FLOOR - at[1] * SS, '#1b55c9', 62 * E.back(clamp(tau / .25)), -.06, 1 - prog(tau, 1.3, .25)); }
  if (shown && kind === 'no') label('אסור!', CX + (REFX + 150) * SS, 250, '#e5383b', 78 * E.back(clamp((lt - tv) / .25)), -.07);
  ctx.restore();
  ctx.restore();
  glow(kind, shown ? clamp((lt - tv) / .2) * fout : 0);
}
function drawZoom(f, tau, src) { // wrist close-up bubble
  const c = f.c, r = f.r, a = clamp(tau / .25); ctx.save(); ctx.globalAlpha *= a;
  ctx.strokeStyle = '#0b1b3a'; ctx.lineWidth = 4; ctx.setLineDash([10, 8]); ctx.beginPath(); ctx.moveTo(src[0], src[1]); ctx.lineTo(c[0], c[1] + r); ctx.stroke(); ctx.setLineDash([]);
  ctx.beginPath(); ctx.arc(c[0], c[1], r + 7, 0, 7); ctx.fillStyle = '#0b1b3a'; ctx.fill(); ctx.beginPath(); ctx.arc(c[0], c[1], r, 0, 7); ctx.fillStyle = '#fff'; ctx.fill();
  ctx.save(); ctx.beginPath(); ctx.arc(c[0], c[1], r, 0, 7); ctx.clip();
  const bend = lerp(0, 1.75, E.io(prog(tau, .15, .7))) + Math.sin(tau * 9) * .05 * clamp(tau - .9);
  const w = [c[0] - 6, c[1] + 18]; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  const seg = (x0, y0, x1, y1, col, lw) => { ctx.strokeStyle = '#0b1b3a'; ctx.lineWidth = lw + 9; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); ctx.strokeStyle = col; ctx.lineWidth = lw; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); };
  seg(w[0] + 130, w[1] + 34, w[0], w[1], '#2f80ff', 30); // forearm
  const ha = Math.PI + .26 + bend; const hx = w[0] + Math.cos(ha) * 62, hy = w[1] + Math.sin(ha) * 62; seg(w[0], w[1], hx, hy, '#2f80ff', 26); // hand
  seg(hx - 4, hy - 30, hx + 30, hy + 4, '#ffffff', 22); // attacker's grip
  ctx.restore();
  ctx.strokeStyle = '#e5383b'; ctx.lineWidth = 7; ctx.beginPath(); ctx.arc(w[0], w[1], 40, Math.PI + .3, Math.PI + .3 + Math.max(.2, bend), false); ctx.stroke();
  ctx.restore();
}
function renderOutro(lt, seg) {
  if (setText('outro', '', 'לפני כל תחרות –<br>קראו את החוקים שלה!', '', 80)) {
    $('#sub').innerHTML = ''; setChips();
    $('#pills').innerHTML = '<div class="pill a" id="pill0"><span>כל ארגון, כל גיל וכל חגורה – חוקים אחרים</span></div>'; fit($('#pill0'), 1000, 43);
  }
  const fin = prog(lt, 0, .3); tz(fin, (1 - E.out(fin)) * 26); $('#titlezone').style.transform += ' translateY(-8px)';
  const pe = $('#pill0'), pu = prog(lt, .5, .35); pe.style.transform = `translateY(40px) scale(${E.back(pu)})`; pe.style.opacity = clamp(pu * 3);
  for (let i = 0; i < 4; i++) { const el = $('#chip' + i); el.className = 'chip'; el.style.opacity = 0; }
  ctx.clearRect(0, 0, SW, SH); ctx.drawImage(bg, 0, 0);
  // handshake, then winner
  const hs = prog(lt, .2, .5), sh = Math.sin(lt * 14) * 7 * (lt > .7 && lt < 1.5 ? 1 : 0);
  let A = p(1, [-104, 141], [-96, 240], [-110, 150], [-4, 178 + sh], [-84, 0], [-126, 0]), B = p(-1, [104, 141], [96, 240], [110, 150], [4, 178 + sh], [84, 0], [126, 0]);
  A = lerpPose(relaxR(-104), A, E.io(hs)); B = lerpPose(relaxL(104), B, E.io(hs));
  const wu = E.io(prog(lt, 1.6, .5));
  if (wu > 0) { const cl = Math.abs(Math.sin(lt * 11)) * 12;
    A = lerpPose(A, p(1, [-104, 142], [-104, 242], [-150, 322], [-58, 326], [-84, 0], [-126, 0], { eL: 1, eR: -1 }), wu);
    B = lerpPose(B, p(-1, [104, 141], [98, 240], [52 + cl, 205], [50 - cl, 205], [84, 0], [126, 0]), wu); }
  const R = lerpPose(refPose('watch'), p(1, [0, 141], [6, 240], [-8, 150], [112, 250], [24, 0], [-22, 0]), wu);
  drawRef(R, 0, null, 0);
  const sa = 1 - prog(lt, 2.9, .4) * .0;
  drawFighters(solve(A), solve(B), 'AB', Math.min(1, prog(lt, 0, .15)) * sa);
  const o = $('#outro'), cu = prog(lt, 2.7, .45); o.style.opacity = clamp(cu * 2.5); o.style.transform = `translateY(${(1 - E.out(cu)) * 80}px) scale(${lerp(.85, 1, E.back(cu))})`;
}

function renderAt(t) {
  t = clamp(t, 0, TOTAL - 1e-4);
  const seg = SEG.find(s => t >= s.t0 && t < s.t0 + s.dur) || SEG[SEG.length - 1], lt = t - seg.t0;
  if (seg.type !== 'outro') { $('#outro').style.opacity = 0; }
  if (seg.type === 'intro') renderIntro(lt, seg); else if (seg.type === 'sc') renderScenario(lt, seg); else renderOutro(lt, seg);
}

/* ---------- debug contact sheet: every keyframe of chosen scenarios ---------- */
function sheet(ids, extra = [.6]) {
  const host = $('#sheet'); host.style.display = 'block'; $('#stage').style.display = 'none'; host.innerHTML = ''; host.style.cssText = 'display:flex;flex-wrap:wrap;width:1944px;background:#fff;direction:ltr';
  (ids || SCN.map((_, i) => i)).forEach(i => {
    const sc = SCN[i];
    const times = sc.keys.map(k => Math.max(k.t, .13)).concat(extra.map(e => sc.keys[sc.keys.length - 1].t + e));
    times.forEach(tm => { const seg = SEG.find(s => s.sc === sc); renderScenario(tm, seg); const c = document.createElement('canvas'); c.width = 648; c.height = 336;
      const g = c.getContext('2d'); g.drawImage(cv, 0, 140, 1080, 560, 0, 0, 648, 336);
      // grid every 50 units
      g.font = '11px sans-serif'; g.fillStyle = 'rgba(0,0,0,.55)'; g.strokeStyle = 'rgba(0,0,0,.13)'; g.lineWidth = 1;
      const k = 648 / 1080, flip = sc.flip ? -1 : 1, dx = sc.dx || 0;
      for (let u = -350; u <= 350; u += 50) { const px = (CX + (u * flip + dx) * SS) * k; g.beginPath(); g.moveTo(px, 0); g.lineTo(px, 336); g.stroke(); g.fillText(u, px + 2, 332); }
      for (let u = 0; u <= 300; u += 50) { const py = (FLOOR - u * SS - 140) * k; g.beginPath(); g.moveTo(0, py); g.lineTo(648, py); g.stroke(); g.fillText(u, 2, py - 2); }
      g.fillStyle = '#000'; g.font = 'bold 15px sans-serif'; g.fillText(`#${i + 1} t=${tm.toFixed(2)}`, 8, 16); host.appendChild(c); });
  });
}

function strip(ids, t0 = .12, t1 = 1.75, step = .18, cw = 388) {
  const host = $('#sheet'); $('#stage').style.display = 'none'; host.innerHTML = ''; host.style.cssText = 'display:flex;flex-wrap:wrap;width:' + cw * 5 + 'px;background:#fff;direction:ltr';
  const ch = Math.round(cw * 560 / 1080);
  ids.forEach(i => { const sc = SCN[i], seg = SEG.find(s => s.sc === sc);
    for (let tm = t0; tm <= t1 + 1e-6; tm += step) { renderScenario(tm, seg); const c = document.createElement('canvas'); c.width = cw; c.height = ch; const g = c.getContext('2d'); g.drawImage(cv, 0, 140, 1080, 560, 0, 0, cw, ch);
      g.fillStyle = '#000'; g.font = 'bold 14px sans-serif'; g.fillText(`#${i + 1} t=${tm.toFixed(2)}`, 6, 15); host.appendChild(c); } });
}

async function init() {
  await document.fonts.load('900 40px Rubik', 'אב Ab'); await document.fonts.load('500 40px Rubik', 'אב Ab'); await document.fonts.ready;
  if (!logo.complete) await new Promise(r => { logo.onload = r; logo.onerror = r; });
  buildBG(); buildTimeline(); setChips(); renderAt(0);
  window.READY = true;
  const qs = new URLSearchParams(location.search);
  if (qs.has('play')) { const t0 = performance.now(); const tick = () => { renderAt(((performance.now() - t0) / 1000) % TOTAL); requestAnimationFrame(tick); }; tick(); }
}
init();
