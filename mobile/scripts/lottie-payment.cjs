// Writes assets/lottie/payment-failed.json (app/plan.tsx, after Razorpay's page closes).
// Failed: a payment card drops in, a red badge pops on its corner, the cross draws in and the card shakes once.
// Plays once and ENDS on the finished picture (Reduce Motion shows only that last frame).
const fs = require('fs');
const path = require('path');

const S = 360;
const FR = 60;
const C = {
  pink: [1, 0.302, 0.553],
  magenta: [0.753, 0.298, 0.941],
  violet: [0.486, 0.361, 1],
  gold: [1, 0.784, 0.341],
  green: [0.169, 0.851, 0.486],
  greenDark: [0.078, 0.204, 0.137],
  red: [1, 0.361, 0.361],
  redDark: [0.227, 0.102, 0.122],
  card: [0.141, 0.122, 0.196],
  cardEdge: [0.42, 0.38, 0.52],
  white: [1, 1, 1],
};

// ─────────────────────────────────────────── keyframes
const EASE = { out: [[0.16, 0.8], [0.3, 1]], inOut: [[0.42, 0], [0.58, 1]], in: [[0.5, 0], [0.9, 0.6]] };
const arr = (v) => (Array.isArray(v) ? v : [v]);
const still = (v) => ({ a: 0, k: v });
/** [[frame, value, ease of the move that starts here]] */
const anim = (kfs) => ({
  a: 1,
  k: kfs.map(([t, v, e = 'out'], n) => {
    if (n === kfs.length - 1) return { t, s: arr(v) };
    const [[ox, oy], [ix, iy]] = EASE[e];
    return { t, s: arr(v), o: { x: [ox], y: [oy] }, i: { x: [ix], y: [iy] } };
  }),
});
const r2 = (n) => Math.round(n * 100) / 100;

// ─────────────────────────────────────────── shapes
const tr = (extra = {}) => ({
  ty: 'tr', p: still([0, 0]), a: still([0, 0]), s: still([100, 100]), r: still(0), o: still(100), sk: still(0), sa: still(0), nm: 'Transform', ...extra,
});
const group = (items, transform) => ({ ty: 'gr', it: [...items, transform ?? tr()], nm: 'Group', np: items.length, bm: 0 });
const fill = (c, o = 100) => ({ ty: 'fl', c: still([...c, 1]), o: still(o), r: 1, bm: 0, nm: 'Fill' });
const stroke = (c, w, o = 100) => ({ ty: 'st', c: still([...c, 1]), o: still(o), w: still(w), lc: 2, lj: 2, bm: 0, nm: 'Stroke' });
const ellipse = (d, x = 0, y = 0) => ({ ty: 'el', s: still([d, d]), p: still([x, y]), d: 1, nm: 'Ellipse' });
const rect = (w, h, x = 0, y = 0, round = 0) => ({ ty: 'rc', s: still([w, h]), p: still([x, y]), r: still(round), d: 1, nm: 'Rect' });
const line = (points, closed = false) => {
  const zero = points.map(() => [0, 0]);
  return { ty: 'sh', ks: still({ c: closed, v: points, i: zero, o: zero }), d: 1, nm: 'Path' };
};
/** Draws a stroke from its start to its end between two frames. */
const draw = (from, to, ease = 'inOut') => ({ ty: 'tm', s: still(0), e: anim([[from, 0, ease], [to, 100]]), o: still(0), m: 1, nm: 'Draw' });
const glow = (c, radius, o) => ({
  ty: 'gf', nm: 'Glow', o: still(o), r: 1, bm: 0, t: 2,
  g: { p: 2, k: still([0, ...c, 1, ...c, 0, 1, 1, 0]) }, s: still([0, 0]), e: still([radius, 0]), h: still(0), a: still(0),
});
/** The app's "bolt" icon (credits), 24×24 centred. */
const BOLT = [[1, -10], [-8, 2], [-1, 2], [-2, 10], [7, -2], [0, -2]];

const film = (name, op) => {
  const layers = [];
  return {
    /** First added = on top. */
    add: (nm, ks, shapes, ip = 0) =>
      layers.push({
        ddd: 0, ind: layers.length + 1, ty: 4, nm, sr: 1, ao: 0, shapes, ip, op: op + 1, st: 0, bm: 0,
        ks: { o: still(100), r: still(0), p: still([S / 2, S / 2, 0]), a: still([0, 0, 0]), s: still([100, 100, 100]), ...ks },
      }),
    save: () => {
      const json = { v: '5.7.4', fr: FR, ip: 0, op, w: S, h: S, nm: name, ddd: 0, assets: [], layers };
      const out = path.join(__dirname, '../assets/lottie', `${name}.json`);
      fs.writeFileSync(out, JSON.stringify(json));
      console.log('ok', out, `${layers.length} layers`, `${(fs.statSync(out).size / 1024).toFixed(1)} KB`);
    },
  };
};
const scale = (v) => [v, v, 100];

// ─────────────────────────────────────────── failed (1.7 s)
{
  const f = film('payment-failed', 102);
  const HIT = 42;
  // Badge and card move together: the same shake on both.
  const shake = [[HIT, 0, 'inOut'], [HIT + 5, -11, 'inOut'], [HIT + 11, 10, 'inOut'], [HIT + 17, -7, 'inOut'], [HIT + 23, 5, 'inOut'], [HIT + 29, -2, 'inOut'], [HIT + 35, 0]];
  const moved = (x, y) => anim(shake.map(([t, dx, e]) => [t, [S / 2 + x + dx, S / 2 + y, 0], e]));
  const BADGE = [48, 32];
  f.add('cross 2', { p: moved(...BADGE) }, [group([line([[8, -8], [-8, 8]]), draw(38, 48, 'out'), stroke(C.white, 5)])], 38);
  f.add('cross 1', { p: moved(...BADGE) }, [group([line([[-8, -8], [8, 8]]), draw(31, 41, 'out'), stroke(C.white, 5)])], 31);
  f.add('badge', { p: moved(...BADGE), s: anim([[22, scale(0)], [36, scale(100)]]) }, [group([ellipse(44), fill(C.red), stroke(C.redDark, 5)])], 22);
  const drop = [[0, [S / 2, S / 2 - 34, 0]], [20, [S / 2, S / 2, 0]]];
  f.add('card', {
    p: anim([...drop, ...shake.map(([t, dx, e]) => [t, [S / 2 + dx, S / 2, 0], e])]),
    r: anim([[0, -9], [20, -4], [HIT, -4, 'inOut'], [HIT + 5, -7, 'inOut'], [HIT + 11, -1, 'inOut'], [HIT + 17, -6, 'inOut'], [HIT + 23, -3, 'inOut'], [HIT + 35, -4]]),
    o: anim([[0, 0], [12, 100]]),
  }, [
    group([rect(26, 5, -29, 21, 2.5), fill(C.white, 45)]),
    group([rect(18, 14, -33, 4, 3.5), fill(C.gold)]),
    group([rect(102, 13, 0, -17), fill(C.white, 22)]),
    group([rect(102, 68, 0, 0, 11), fill(C.card), stroke(C.cardEdge, 2)]),
  ]);
  f.add('ring', { r: still(-90) }, [group([ellipse(156), draw(4, 40), stroke(C.red, 2.5, 60)])], 4);
  f.add('disc', { s: anim([[0, scale(70)], [24, scale(100)]]), o: anim([[0, 0], [18, 100]]) }, [group([ellipse(156), fill(C.redDark, 75)])]);
  f.add('wave', { s: anim([[HIT, scale(100)], [HIT + 40, scale(150)]]), o: anim([[HIT, 45], [HIT + 40, 0]]) }, [group([ellipse(156), stroke(C.red, 2)])], HIT);
  f.add('glow', { s: anim([[0, scale(50)], [40, scale(100)]]), o: anim([[0, 0], [40, 100]]) }, [group([ellipse(340), glow(C.red, 170, 30)])]);
  f.save();
}
