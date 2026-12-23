/**
 * The Geetzy "G Wave" logo, in one place. Same numbers as the Desigma page "Logo v2 – G Wave (refined)"
 * and `scripts/brand-logo.py` (which renders the app icons). Units: a 512 × 512 app-icon canvas.
 */

export const G = {
  centre: 256,
  /** Ring centre-line radius and stroke weight (W). */
  radius: 118,
  weight: 60,
  /** The ring starts at the top-right terminal, runs anticlockwise round to 3 o'clock, then the bar goes in. */
  ringPath: 'M343.69 177.04 A118 118 0 1 0 374 256 L 330 256',
  /** Arc (318° of r 118) + bar (44) ≈ 699: used for the "draw" animation. */
  ringLength: 699,
  /** Sound bars, right to left: x = left edge, h = height; all centred on y 256. Width = 0.4 W. */
  bars: [
    { x: 262, h: 92 },
    { x: 224, h: 60 },
    { x: 186, h: 36 },
  ],
  barWidth: 24,
  /** Gold spark in the G's open mouth. */
  spark: { cx: 392, cy: 204, r: 14 },
  sparkPath:
    'M392 190 C393.68 198.96 397.04 202.32 406 204 C397.04 205.68 393.68 209.04 392 218 C390.32 209.04 386.96 205.68 378 204 C386.96 202.32 390.32 198.96 392 190 Z',
  /** Ring gradient (userSpaceOnUse). */
  gradient: { x1: 150, y1: 128, x2: 372, y2: 392, stops: ['#FF4D8D', '#C04CF0', '#7C5CFF'] as const },
  /** App-icon tile. */
  tile: { radius: 116, top: '#1C1233', bottom: '#0A0712', halo: '#B44CF0', haloEdge: '#7C5CFF' },
  /** Tight box around the mark (no tile). */
  markBox: { x: 100, y: 100, size: 312 },
} as const;

export const GOLD = '#FFC857';
export const GOLD_DEEP = '#F5A524';
export const INK = '#1A1030';

/** color = gradient ring + white bars (dark screens) · colorOnLight = gradient ring + ink bars · white / ink = one colour. */
export type MarkVariant = 'color' | 'colorOnLight' | 'white' | 'ink';

/** Colours for each variant: ring (null = gradient), bars, spark. */
export const markColors = (variant: MarkVariant) => {
  if (variant === 'white') return { ring: '#FFFFFF', bars: '#FFFFFF', spark: '#FFFFFF' };
  if (variant === 'ink') return { ring: INK, bars: INK, spark: INK };
  if (variant === 'colorOnLight') return { ring: null, bars: INK, spark: GOLD_DEEP };
  return { ring: null, bars: '#FFFFFF', spark: GOLD };
};

/** The canvas the mark is drawn in: the full tile, or the tight box around the mark. */
export const markFrame = (tile: boolean) =>
  tile ? { x: 0, y: 0, size: 512 } : { x: G.markBox.x, y: G.markBox.y, size: G.markBox.size };
