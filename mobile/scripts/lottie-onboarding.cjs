// Writes assets/lottie/onboarding-bg.json: the onboarding screen's background ("a rising song").
// Music notes and hearts drift up from the bottom with a soft sway, sparkles twinkle in place, three soft orbs breathe.
// 360×800, 60 fps, seamless 8 s loop, vectors only. Run from mobile/: node scripts/lottie-onboarding.cjs
// Tweak the PARTICLES list below and run again (a LottieFiles export with the same file name can replace it too).
const fs = require('fs');
const path = require('path');

const W = 360;
const H = 800;
const OP = 480; // 8 s at 60 fps; every period below divides it, so frame 480 = frame 0
const FR = 60;

const C = {
  pink: [1, 0.302, 0.553],
  magenta: [0.753, 0.298, 0.941],
  violet: [0.486, 0.361, 1],
  gold: [1, 0.784, 0.341],
  soft: [1, 0.851, 0.918],
};

// ─────────────────────────────────────────── keyframe helpers
const LIN = { o: { x: [0], y: [0] }, i: { x: [1], y: [1] } };
const EASE = { o: { x: [0.42], y: [0] }, i: { x: [0.58], y: [1] } };
const arr = (v) => (Array.isArray(v) ? v : [v]);
/** kfs = [[t, value, ease?, hold?]]: last one has no easing (Lottie ignores it). */
const anim = (kfs) => ({
  a: 1,
  k: kfs.map(([t, v, ease = LIN, hold = false], n) =>
    n === kfs.length - 1 ? { t, s: arr(v) } : { t, s: arr(v), ...(hold ? { h: 1 } : ease) },
  ),
});
const still = (v) => ({ a: 0, k: v });
const r2 = (n) => Math.round(n * 100) / 100;

/** Linear mix of numbers or [x, y, …] arrays. */
const mix = (a, b, f) => (Array.isArray(a) ? a.map((v, k) => r2(v + (b[k] - v) * f)) : r2(a + (b - a) * f));

/**
 * Keyframes of a periodic function over [0, OP]: period P, phase offset (share of P), breakpoints [[share 0..1, value]].
 * The value at share 1 must equal the value at share 0 (it loops); keyframes at the same time are merged.
 */
const periodic = (P, offset, points) => {
  const at = (t) => {
    const s = (((t / P + offset) % 1) + 1) % 1;
    for (let k = 1; k < points.length; k++) {
      const [s0, v0] = points[k - 1];
      const [s1, v1] = points[k];
      if (s <= s1) return mix(v0, v1, (s - s0) / (s1 - s0 || 1));
    }
    return points[points.length - 1][1];
  };
  const times = new Set([0, OP]);
  for (let start = -offset * P - P; start < OP + P; start += P) {
    for (const [share] of points) {
      const t = r2(start + share * P);
      if (t > 0 && t < OP) times.add(t);
    }
  }
  return [...times].sort((a, b) => a - b).map((t) => [t, at(t)]);
};

/** Ping-pong between a and b every half period, eased (sway, rotation, breathing). */
const swing = (P, offset, a, b) => periodic(P, offset, [[0, a], [0.5, b], [1, a]]).map(([t, v]) => [t, v, EASE]);

// ─────────────────────────────────────────── shapes
const fill = (color, opacity = 100) => ({ ty: 'fl', c: still([...color, 1]), o: still(opacity), r: 1, bm: 0, nm: 'Fill' });
const tr = (extra = {}) => ({
  ty: 'tr', p: still([0, 0]), a: still([0, 0]), s: still([100, 100]), r: still(0), o: still(100), sk: still(0), sa: still(0), nm: 'Transform', ...extra,
});
const group = (items, transform) => ({ ty: 'gr', it: [...items, transform ?? tr()], nm: 'Group', np: items.length, bm: 0 });
const ellipse = (w, h, x = 0, y = 0) => ({ ty: 'el', s: still([w, h]), p: still([x, y]), d: 1, nm: 'Ellipse' });
const rect = (w, h, x, y, round = 0) => ({ ty: 'rc', s: still([w, h]), p: still([x, y]), r: still(round), d: 1, nm: 'Rect' });
const pathShape = (v, i, o, closed = true) => ({ ty: 'sh', ks: still({ c: closed, v, i, o }), d: 1, nm: 'Path' });

/** ♪ — tilted oval head, stem, curled flag. About 22×36. */
const note = (color) => [
  group([ellipse(13, 9.5), fill(color)], tr({ p: still([0, 13]), r: still(-22) })),
  group([rect(2.6, 28, 5.4, -1, 1.3), fill(color)]),
  group([
    pathShape(
      [[4.1, -15], [14, -6], [12.5, 4], [11.6, 3.2], [11.4, -4.5], [4.1, -9.5]],
      [[0, 0], [0, -5], [2.5, -3], [0, 0], [1.5, 3], [0, 0]],
      [[3, 2], [1, 4], [0, 0], [1, -2.5], [-2.5, -2], [0, 0]],
    ),
    fill(color),
  ]),
];
/** ♫ — two heads joined by a beam. About 30×34. */
const doubleNote = (color) => [
  group([ellipse(12, 9), fill(color)], tr({ p: still([-8, 13]), r: still(-22) })),
  group([ellipse(12, 9), fill(color)], tr({ p: still([10, 9]), r: still(-22) })),
  group([rect(2.4, 25, -2.6, 0, 1.2), fill(color)]),
  group([rect(2.4, 25, 15.4, -4, 1.2), fill(color)]),
  group([pathShape([[-3.8, -13], [16.6, -17], [16.6, -11], [-3.8, -7]], [[0, 0], [0, 0], [0, 0], [0, 0]], [[0, 0], [0, 0], [0, 0], [0, 0]]), fill(color)]),
];
/** ♥ about 20×18. */
const heart = (color) => [
  group([
    pathShape(
      [[0, 8], [-10, -1], [-5, -9], [0, -5], [5, -9], [10, -1]],
      [[3, 3], [0, 4], [-3.5, 0], [-1.5, -3], [-2, 0], [2, -4]],
      [[-3, -3], [0, -4], [2, 0], [1.5, -3], [3.5, 0], [0, 4]],
    ),
    fill(color),
  ]),
];
/** ✦ four-point sparkle about 20×20 (sides curve inwards). */
const sparkle = (color) => [
  group([
    pathShape(
      [[0, -10], [10, 0], [0, 10], [-10, 0]],
      [[-1, 6], [-6, -1], [1, -6], [6, 1]],
      [[1, 6], [-6, 1], [-1, -6], [6, -1]],
    ),
    fill(color),
  ]),
];
/** A soft orb: radial gradient from the colour to transparent. */
const orb = (color, radius) => [
  group([
    ellipse(radius * 2, radius * 2),
    {
      ty: 'gf', nm: 'Glow', o: still(100), r: 1, bm: 0, t: 2,
      g: { p: 2, k: still([0, ...color, 1, ...color, 0, 1, 1, 0]) },
      s: still([0, 0]), e: still([radius, 0]), h: still(0), a: still(0),
    },
  ]),
];

// ─────────────────────────────────────────── particles
// rise: [x, period, offset, size %, peak opacity %, colour, kind]
const RISERS = [
  [42, 480, 0.0, 95, 70, 'pink', 'note'],
  [300, 480, 0.17, 80, 60, 'violet', 'double'],
  [118, 480, 0.34, 70, 55, 'gold', 'note'],
  [232, 480, 0.5, 100, 65, 'magenta', 'double'],
  [70, 480, 0.67, 75, 55, 'violet', 'note'],
  [328, 480, 0.84, 85, 60, 'pink', 'note'],
  [186, 240, 0.12, 70, 55, 'pink', 'heart'],
  [272, 240, 0.62, 60, 50, 'gold', 'heart'],
  [24, 240, 0.4, 55, 45, 'magenta', 'heart'],
  [154, 240, 0.88, 65, 50, 'soft', 'heart'],
];
// twinkle: [x, y, period, offset, size %, peak opacity %, colour]
const TWINKLES = [
  [64, 120, 160, 0.0, 70, 80, 'gold'],
  [296, 86, 160, 0.33, 55, 75, 'soft'],
  [210, 196, 240, 0.5, 60, 70, 'pink'],
  [30, 330, 160, 0.66, 45, 65, 'violet'],
  [336, 300, 240, 0.15, 65, 70, 'gold'],
  [150, 52, 240, 0.8, 50, 70, 'soft'],
];
// orbs: [x, y, radius, colour, peak opacity %, offset]
const ORBS = [
  [60, 140, 170, 'pink', 30, 0],
  [310, 110, 150, 'violet', 32, 0.33],
  [200, 620, 190, 'magenta', 18, 0.66],
];

const layers = [];
let ind = 1;
const layer = (nm, ks, shapes) => layers.push({ ddd: 0, ind: ind++, ty: 4, nm, sr: 1, ks, ao: 0, shapes, ip: 0, op: OP, st: 0, bm: 0 });
const KIND = { note, double: doubleNote, heart };

for (const [x, P, offset, size, peak, color, kind] of RISERS) {
  const bottom = H + 40;
  const top = -50;
  // Rise linearly; at each wrap hold the top for half a frame, then start again at the bottom
  // (invisible: the opacity is 0 there).
  const yAt = (t) => bottom + (top - bottom) * ((((t / P + offset) % 1) + 1) % 1);
  const wraps = [];
  for (let k = 1; (k - offset) * P < OP; k++) if ((k - offset) * P > 0) wraps.push(r2((k - offset) * P));
  const pos = [[0, [x, r2(yAt(0)), 0], LIN]];
  for (const t of wraps) pos.push([t, [x, top, 0], LIN, true], [r2(t + 0.5), [x, bottom, 0], LIN]);
  // a wrap exactly on the last frame: end at the top (frame 0 starts at the bottom again)
  const endsOnWrap = Math.abs(((OP / P + offset) % 1)) < 1e-6 || Math.abs(((OP / P + offset) % 1) - 1) < 1e-6;
  pos.push([OP, [x, endsOnWrap ? top : r2(yAt(OP)), 0], LIN]);
  const opacity = periodic(P, offset, [[0, 0], [0.15, peak], [0.82, peak], [1, 0]]);
  layer(
    `${kind} ${color}`,
    {
      o: anim(opacity),
      r: anim(swing(P / 2, offset, -14, 14)),
      p: anim(pos),
      a: still([0, 0, 0]),
      s: still([size, size, 100]),
    },
    [group(KIND[kind](C[color]), tr({ p: anim(swing(P / 3, offset, [-12, 0], [12, 0])) }))],
  );
}

for (const [x, y, P, offset, size, peak, color] of TWINKLES) {
  layer(
    `sparkle ${color}`,
    {
      o: anim(periodic(P, offset, [[0, 0], [0.3, peak], [0.55, peak * 0.6], [0.8, 0], [1, 0]])),
      r: anim(swing(P, offset, -20, 20)),
      p: still([x, y, 0]),
      a: still([0, 0, 0]),
      s: anim(periodic(P, offset, [[0, 20], [0.3, size], [0.55, size * 0.75], [0.8, 20], [1, 20]]).map(([t, v]) => [t, [v, v, 100], EASE])),
    },
    [group(sparkle(C[color]))],
  );
}

for (const [x, y, radius, color, peak, offset] of ORBS) {
  layer(
    `orb ${color}`,
    {
      o: anim(swing(OP, offset, peak * 0.6, peak)),
      r: still(0),
      p: anim(periodic(OP, offset, [[0, [x, y, 0]], [0.25, [x + 24, y - 18, 0]], [0.5, [x, y - 30, 0]], [0.75, [x - 24, y - 14, 0]], [1, [x, y, 0]]])
        .map(([t, v]) => [t, v, EASE])),
      a: still([0, 0, 0]),
      s: still([100, 100, 100]),
    },
    orb(C[color], radius),
  );
}

const json = { v: '5.7.4', fr: FR, ip: 0, op: OP, w: W, h: H, nm: 'onboarding-bg', ddd: 0, assets: [], layers };
const out = path.join(process.cwd(), 'assets/lottie/onboarding-bg.json');
fs.writeFileSync(out, JSON.stringify(json));
console.log('ok', out, `${layers.length} layers`, `${(fs.statSync(out).size / 1024).toFixed(1)} KB`);
