'use client';

import { useEffect, useRef, useState } from 'react';
import { AREA_METHOD, AREA_SURE, type ContentBox } from '@/lib/analyzer';
import { RATIO, box916, clampBox, nudge, type Box } from '@/lib/cropBox';

/**
 * Shows one uncropped frame of the uploaded file with the detected video area on top (outside dimmed).
 * The admin drags the box (it stays 9:16), resizes it with the slider or arrow keys, and either confirms the area
 * (when the job is waiting for it) or measures again with the new area.
 */
export function CropEditor({
  frameUrl, srcW, srcH, area, waiting, busy, onConfirm, onApply,
}: {
  frameUrl: string; srcW: number; srcH: number; area: ContentBox; waiting: boolean; busy: boolean;
  onConfirm: () => void; onApply: (box: Box) => void;
}) {
  const detected: Box = clampBox([area.x, area.y, area.w, area.h], srcW, srcH);
  const [box, setBox] = useState<Box>(detected);
  const ref = useRef<HTMLDivElement>(null);
  const drag = useRef<{ px: number; py: number; box: Box } | null>(null);
  const changed = box.some((v, i) => Math.abs(v - detected[i]) > 1);

  // a new analysis result (after Re-measure) moves the box to the new detected area
  const key = detected.join(',');
  useEffect(() => { setBox(key.split(',').map(Number) as Box); }, [key]);

  const scale = () => (ref.current ? ref.current.clientWidth / srcW : 1);

  function onDown(e: React.PointerEvent) {
    (e.target as Element).setPointerCapture(e.pointerId);
    drag.current = { px: e.clientX, py: e.clientY, box };
  }
  function onMove(e: React.PointerEvent) {
    if (!drag.current) return;
    const s = scale();
    const [x, y, w, h] = drag.current.box;
    setBox(clampBox([x + (e.clientX - drag.current.px) / s, y + (e.clientY - drag.current.py) / s, w, h], srcW, srcH));
  }
  function onKey(e: React.KeyboardEvent) {
    const moved = nudge(box, e.key, srcW, srcH);
    if (moved) { e.preventDefault(); setBox(moved); }
  }

  const [x, y, w, h] = box;
  const pct = (v: number, of: number) => `${(v / of) * 100}%`;
  const sure = area.confidence ?? 1;
  const isFull = w >= srcW - 2 && h >= srcH - 2;
  const sizePct = Math.round((h / srcH) * 100);

  return (
    <div className="space-y-2">
      <p className="text-xs text-ink-muted">
        {area.method === 'full'
          ? `Whole frame used (${srcW}×${srcH}). No 9:16 part found.`
          : `${area.inner_aspect && Math.abs(area.inner_aspect - RATIO) < 0.02 ? '9:16' : 'Picture'} found inside ${srcW}×${srcH} · ${AREA_METHOD[area.method ?? 'bars'] ?? area.method}`}
        {area.method !== 'manual' && <> · <b className={sure >= AREA_SURE ? 'text-ok' : 'text-gold'}>{Math.round(sure * 100)}% sure</b></>}
      </p>

      <div
        ref={ref} className="relative w-full select-none overflow-hidden rounded-xl border border-line bg-black"
        style={{ aspectRatio: `${srcW} / ${srcH}` }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={frameUrl} alt="A frame of the uploaded video" className="absolute inset-0 h-full w-full object-fill" draggable={false} />
        <div
          role="slider" tabIndex={0} aria-label="Video area: drag, or use the arrow keys"
          aria-valuetext={`x ${x}, y ${y}, ${w} by ${h} pixels`} aria-valuenow={x} aria-valuemin={0} aria-valuemax={srcW - w}
          onPointerDown={onDown} onPointerMove={onMove} onPointerUp={() => { drag.current = null; }} onKeyDown={onKey}
          className="absolute cursor-move touch-none rounded-sm border-2 border-gold outline-none focus-visible:ring-2 focus-visible:ring-violet"
          style={{ left: pct(x, srcW), top: pct(y, srcH), width: pct(w, srcW), height: pct(h, srcH), boxShadow: '0 0 0 9999px rgba(0,0,0,0.6)' }}
        >
          <span className="absolute left-1 top-1 rounded bg-black/70 px-1 text-[10px] font-bold text-gold">VIDEO</span>
        </div>
      </div>

      <label className="block text-xs text-ink-muted">
        Size: {sizePct}% of the height
        <input
          type="range" min={30} max={100} value={sizePct} className="mt-1 w-full accent-violet"
          onChange={(e) => setBox(box916(x + w / 2, y + h / 2, (Number(e.target.value) / 100) * srcH, srcW, srcH))}
        />
      </label>

      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-glass text-xs" onClick={() => setBox(box916(x + w / 2, srcH / 2, srcH, srcW, srcH))}>Fit height (9:16)</button>
        <button type="button" className="btn-glass text-xs" onClick={() => setBox([0, 0, srcW, srcH])}>Whole frame</button>
        {changed && <button type="button" className="btn-glass text-xs" onClick={() => setBox(detected)}>Undo</button>}
      </div>

      <div className="flex flex-col gap-2">
        {waiting && !changed && (
          <button type="button" className="btn-primary" disabled={busy} onClick={onConfirm}>Looks right → design it</button>
        )}
        {(changed || !waiting) && (
          <button
            type="button" className={changed ? 'btn-primary' : 'btn-glass'} disabled={busy || (!changed && !waiting && area.method === 'manual')}
            onClick={() => window.confirm(`Measure the video again inside this area${isFull ? ' (whole frame)' : ''}, then let Claude design it? Uses one Claude call.`) && onApply(box)}
          >
            {changed ? 'Use this area → measure again' : 'Measure again with this area'}
          </button>
        )}
        <p className="text-[11px] text-ink-faint">Drag the box onto the real video. Everything outside it (bars, blurred sides, logos) is ignored.</p>
      </div>
    </div>
  );
}
