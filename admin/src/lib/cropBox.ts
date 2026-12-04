/** 9:16 picture-area box maths, shared by the area editor (after analysis) and the Prepare screen (before it). */

export type Box = [number, number, number, number]; // x, y, w, h in source pixels
export const RATIO = 9 / 16;

export function clampBox([x, y, w, h]: Box, sw: number, sh: number): Box {
  w = Math.max(16, Math.min(w, sw));
  h = Math.max(16, Math.min(h, sh));
  return [Math.round(Math.min(Math.max(0, x), sw - w)), Math.round(Math.min(Math.max(0, y), sh - h)), Math.round(w), Math.round(h)];
}

/** The biggest 9:16 box of `height` (source px) centred on (cx, cy). */
export function box916(cx: number, cy: number, height: number, sw: number, sh: number): Box {
  let h = Math.min(height, sh);
  let w = h * RATIO;
  if (w > sw) { w = sw; h = w / RATIO; }
  return clampBox([cx - w / 2, cy - h / 2, w, h], sw, sh);
}

/** The full-height 9:16 box in the middle (or the whole frame when the file is already vertical). */
export function centred916(sw: number, sh: number): Box {
  return box916(sw / 2, sh / 2, sh, sw, sh);
}

/** Move a box with the arrow keys; null when the key is not an arrow. */
export function nudge(box: Box, key: string, sw: number, sh: number): Box | null {
  const step = Math.max(2, Math.round(sw * 0.01));
  const [x, y, w, h] = box;
  const moves: Record<string, Box> = {
    ArrowLeft: [x - step, y, w, h], ArrowRight: [x + step, y, w, h], ArrowUp: [x, y - step, w, h], ArrowDown: [x, y + step, w, h],
  };
  return moves[key] ? clampBox(moves[key], sw, sh) : null;
}
