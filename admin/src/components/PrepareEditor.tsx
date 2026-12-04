'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { startPrepared } from '@/app/(dash)/analyzer/actions';
import { DirectionBox } from './DirectionBox';
import { MAX_VIDEO_SEC, MIN_TRIM_SEC, clock, type AnalysisRow } from '@/lib/analyzer';
import { RATIO, box916, centred916, clampBox, nudge, type Box } from '@/lib/cropBox';
import { decodeAudio, tempoOf, toMono, type MonoAudio } from '@/lib/tempo';
import { uploadTemplateFile } from '@/lib/upload';
import { encodeWav, isSilent } from '@/lib/wav';

const THUMBS = 12;
const THUMB_H = 64;
const NUDGE_SEC = 0.1;

type Drag = { kind: 'start' | 'end' | 'range' | 'seek'; x0: number; start0: number; end0: number } | null;

const round1 = (v: number) => Math.round(v * 10) / 10;

/** Grabs a strip of small frames in the browser (no backend): seek a hidden video and draw each frame to a canvas. */
async function grabThumbs(src: string, duration: number, signal: { stop: boolean }): Promise<string[]> {
  const v = document.createElement('video');
  v.muted = true; v.preload = 'auto'; v.src = src;
  await new Promise<void>((ok, bad) => { v.onloadeddata = () => ok(); v.onerror = () => bad(new Error('thumbs')); });
  const h = THUMB_H * 2;
  const w = Math.max(16, Math.round((h * v.videoWidth) / Math.max(1, v.videoHeight)));
  const canvas = Object.assign(document.createElement('canvas'), { width: w, height: h });
  const g = canvas.getContext('2d');
  const out: string[] = [];
  for (let i = 0; i < THUMBS && !signal.stop; i++) {
    v.currentTime = Math.min(duration - 0.05, ((i + 0.5) * duration) / THUMBS);
    await new Promise<void>((ok) => { v.onseeked = () => ok(); });
    g?.drawImage(v, 0, 0, w, h);
    out.push(canvas.toDataURL('image/jpeg', 0.6));
  }
  v.removeAttribute('src'); v.load();
  return out;
}

/**
 * The Prepare screen: the admin watches the reference video, chooses the part to copy (max 30 s) on the timeline and,
 * when the file is not a clean 9:16 video, drags the 9:16 box over the real picture. "Analyze this part" saves both
 * (plus the tempo of that part, measured here) and starts the backend: measure -> Claude -> checker.
 */
export function PrepareEditor({ row, videoUrl }: { row: AnalysisRow; videoUrl: string }) {
  const router = useRouter();
  const video = useRef<HTMLVideoElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const boxDrag = useRef<{ px: number; py: number; box: Box } | null>(null);
  const trimDrag = useRef<Drag>(null);

  const [duration, setDuration] = useState(0);
  const [src, setSrc] = useState<{ w: number; h: number } | null>(null);
  const [start, setStart] = useState(row.trim_start ?? 0);
  const [end, setEnd] = useState(row.trim_end ?? 0);
  const [now, setNow] = useState(row.trim_start ?? 0);
  const [playing, setPlaying] = useState(false);
  const [loop, setLoop] = useState(true);
  const [manual, setManual] = useState(!!row.crop);
  const [box, setBox] = useState<Box | null>(row.crop && row.crop.length === 4 ? (row.crop as Box) : null);
  const [thumbs, setThumbs] = useState<string[]>([]);
  const [audio, setAudio] = useState<MonoAudio | null | 'loading'>('loading');
  const [sound, setSound] = useState<AudioBuffer | null>(null); // all channels, to keep the video's own audio
  const [keepSound, setKeepSound] = useState(true);
  const [bpm, setBpm] = useState<number | null>(null);
  const [busy, setBusy] = useState<boolean | 'sound'>(false);
  const [error, setError] = useState('');
  const [direction, setDirection] = useState(row.direction ?? '');

  const len = end - start;
  const vertical = src ? Math.abs(src.w / src.h - RATIO) / RATIO < 0.04 : false;

  // ── video metadata: length + size, and the first trim window
  function onMeta() {
    const v = video.current;
    if (!v) return;
    const d = v.duration;
    setDuration(d);
    setSrc({ w: v.videoWidth, h: v.videoHeight });
    if (!(row.trim_end && row.trim_end <= d + 0.1)) {
      setStart(0);
      setEnd(round1(Math.min(d, MAX_VIDEO_SEC)));
    }
    v.currentTime = row.trim_start ?? 0;
  }

  // ── one download of the file for the thumbnails + the tempo (no CORS-tainted canvas, one audio decode)
  useEffect(() => {
    if (!duration) return;
    const signal = { stop: false };
    let objectUrl = '';
    (async () => {
      try {
        const res = await fetch(videoUrl);
        if (!res.ok) throw new Error(String(res.status));
        const blob = await res.blob();
        if (signal.stop) return;
        objectUrl = URL.createObjectURL(blob);
        const [buffer, strip] = await Promise.all([
          decodeAudio(blob),
          grabThumbs(objectUrl, duration, signal).catch(() => [] as string[]),
        ]);
        if (signal.stop) return;
        setSound(buffer);
        setAudio(buffer ? toMono(buffer) : null);
        setThumbs(strip);
      } catch {
        if (!signal.stop) setAudio(null);
      }
    })();
    return () => { signal.stop = true; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [videoUrl, duration]);

  // ── tempo of the chosen part (debounced while a handle moves)
  useEffect(() => {
    if (!audio || audio === 'loading' || len <= 0) return;
    const t = setTimeout(() => setBpm(tempoOf(audio, { start, end })), 250);
    return () => clearTimeout(t);
  }, [audio, start, end, len]);

  // ── playhead (smooth while playing) + "Play selection" loop
  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const tick = () => {
      const v = video.current;
      if (v) {
        if (loop && v.currentTime >= end - 0.03) v.currentTime = start;
        setNow(v.currentTime);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, loop, start, end]);

  const seek = useCallback((t: number) => {
    const v = video.current;
    if (!v || !duration) return;
    const c = Math.max(0, Math.min(duration, t));
    v.currentTime = c;
    setNow(c);
  }, [duration]);

  function togglePlay() {
    const v = video.current;
    if (!v) return;
    if (v.paused) {
      if (loop && (v.currentTime < start || v.currentTime >= end - 0.05)) v.currentTime = start;
      void v.play();
    } else v.pause();
  }

  // ── trim rules: at least 1 s, at most 30 s, inside the file
  const setStartSafe = useCallback((t: number) => {
    const s = round1(Math.max(0, Math.max(end - MAX_VIDEO_SEC, Math.min(t, end - MIN_TRIM_SEC))));
    setStart(s);
    return s;
  }, [end]);
  const setEndSafe = useCallback((t: number) => {
    const e = round1(Math.min(duration, Math.min(start + MAX_VIDEO_SEC, Math.max(t, start + MIN_TRIM_SEC))));
    setEnd(e);
    return e;
  }, [start, duration]);

  const timeAt = (clientX: number) => {
    const r = track.current?.getBoundingClientRect();
    if (!r || !duration) return 0;
    return Math.max(0, Math.min(duration, ((clientX - r.left) / r.width) * duration));
  };

  function onTrackDown(e: React.PointerEvent) {
    const kind = ((e.target as HTMLElement).closest('[data-drag]') as HTMLElement | null)?.dataset.drag as 'start' | 'end' | 'range' | undefined;
    track.current?.setPointerCapture(e.pointerId);
    trimDrag.current = { kind: kind ?? 'seek', x0: e.clientX, start0: start, end0: end };
    if (!kind) seek(timeAt(e.clientX));
  }
  function onTrackMove(e: React.PointerEvent) {
    const d = trimDrag.current;
    if (!d || !duration) return;
    const r = track.current!.getBoundingClientRect();
    const dt = ((e.clientX - d.x0) / r.width) * duration;
    if (d.kind === 'seek') seek(timeAt(e.clientX));
    else if (d.kind === 'start') seek(setStartSafe(d.start0 + dt));
    else if (d.kind === 'end') seek(setEndSafe(d.end0 + dt));
    else {
      const l = d.end0 - d.start0;
      const s = round1(Math.max(0, Math.min(duration - l, d.start0 + dt)));
      setStart(s); setEnd(round1(s + l)); seek(s);
    }
  }
  function handleKey(which: 'start' | 'end', e: React.KeyboardEvent) {
    const step = e.shiftKey ? 1 : NUDGE_SEC;
    const dir = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -1 : 0;
    if (!dir) return;
    e.preventDefault();
    seek(which === 'start' ? setStartSafe(start + dir * step) : setEndSafe(end + dir * step));
  }

  // ── the 9:16 area over the live video
  const scale = () => (stage.current && src ? stage.current.clientWidth / src.w : 1);
  function chooseManual(on: boolean) {
    setManual(on);
    if (on && !box && src) setBox(centred916(src.w, src.h));
  }
  function onBoxDown(e: React.PointerEvent) {
    if (!box) return;
    (e.target as Element).setPointerCapture(e.pointerId);
    boxDrag.current = { px: e.clientX, py: e.clientY, box };
  }
  function onBoxMove(e: React.PointerEvent) {
    if (!boxDrag.current || !src) return;
    const s = scale();
    const [x, y, w, h] = boxDrag.current.box;
    setBox(clampBox([x + (e.clientX - boxDrag.current.px) / s, y + (e.clientY - boxDrag.current.py) / s, w, h], src.w, src.h));
  }

  async function analyze() {
    if (!src) return;
    setError(''); setBusy(true);
    // the video's own sound of the chosen part -> a WAV in template-media (the backend cannot read audio)
    let audioPath: string | null = null;
    if (withSound && sound) {
      setBusy('sound');
      const file = new File([encodeWav(sound, start, end)], 'original-audio.wav', { type: 'audio/wav' });
      const up = await uploadTemplateFile('song', file);
      if ('error' in up) { setError(`Could not save the video's sound: ${up.error}`); setBusy(false); return; }
      audioPath = up.path;
    }
    setBusy(true);
    const res = await startPrepared(row.id, {
      trimStart: start, trimEnd: end, crop: manual && box ? box : null, srcW: src.w, srcH: src.h,
      bpm: bpm && bpm >= 40 && bpm <= 240 ? bpm : null, direction, audioPath,
    });
    if (res.error) { setError(res.error); setBusy(false); return; }
    router.refresh();
  }

  // silent part (or no audio track) = nothing to keep. Debounced like the tempo, the check reads every sample.
  const [silent, setSilent] = useState(true);
  useEffect(() => {
    if (!sound || len <= 0) { setSilent(true); return; }
    const t = setTimeout(() => setSilent(isSilent(sound, start, end)), 250);
    return () => clearTimeout(t);
  }, [sound, start, end, len]);
  const withSound = keepSound && !!sound && !silent;

  const pct = (t: number) => (duration ? `${(t / duration) * 100}%` : '0%');
  const tooLong = len > MAX_VIDEO_SEC + 0.05;
  const sizePct = box && src ? Math.round((box[3] / src.h) * 100) : 100;
  const ticks = useMemo(() => {
    if (!duration) return [];
    const every = duration > 40 ? 10 : duration > 15 ? 5 : 2;
    return Array.from({ length: Math.floor(duration / every) + 1 }, (_, i) => i * every);
  }, [duration]);

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
      {/* ── left: preview + timeline */}
      <section className="card space-y-4 p-4 sm:p-5">
        <div className="flex justify-center rounded-xl bg-black/40 p-2">
          <div
            ref={stage} className="relative select-none overflow-hidden rounded-lg bg-black"
            style={src ? { aspectRatio: `${src.w} / ${src.h}`, width: `min(100%, calc(62vh * ${src.w / src.h}))` } : { width: '100%', aspectRatio: '16 / 9' }}
          >
            <video
              ref={video} src={videoUrl} playsInline preload="auto" className="absolute inset-0 h-full w-full object-fill"
              onLoadedMetadata={onMeta} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
              onSeeked={() => setNow(video.current?.currentTime ?? 0)} onClick={togglePlay}
            />
            {manual && box && src && (
              <div
                role="slider" tabIndex={0} aria-label="Video area: drag it, or use the arrow keys"
                aria-valuetext={`x ${box[0]}, y ${box[1]}, ${box[2]} by ${box[3]} pixels`} aria-valuenow={box[0]} aria-valuemin={0} aria-valuemax={src.w - box[2]}
                onPointerDown={onBoxDown} onPointerMove={onBoxMove} onPointerUp={() => { boxDrag.current = null; }}
                onKeyDown={(e) => { const m = nudge(box, e.key, src.w, src.h); if (m) { e.preventDefault(); setBox(m); } }}
                className="absolute cursor-move touch-none rounded-sm border-2 border-gold outline-none focus-visible:ring-2 focus-visible:ring-violet"
                style={{
                  left: `${(box[0] / src.w) * 100}%`, top: `${(box[1] / src.h) * 100}%`, width: `${(box[2] / src.w) * 100}%`,
                  height: `${(box[3] / src.h) * 100}%`, boxShadow: '0 0 0 9999px rgba(0,0,0,0.6)',
                }}
              >
                <span className="absolute left-1 top-1 rounded bg-black/70 px-1 text-[10px] font-bold text-gold">9:16</span>
              </div>
            )}
            {!src && <p className="absolute inset-0 grid place-items-center text-sm text-ink-muted">Loading the video…</p>}
          </div>
        </div>

        {/* transport */}
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className="btn-glass w-24" onClick={togglePlay} disabled={!duration}>{playing ? 'Pause' : '▶ Play'}</button>
          <label className="flex items-center gap-2 text-sm text-ink-2">
            <input type="checkbox" className="accent-violet" checked={loop} onChange={(e) => setLoop(e.target.checked)} />
            Loop the chosen part
          </label>
          <span className="ml-auto font-mono text-sm tabular-nums text-ink-muted">{clock(now)} / {clock(duration)}</span>
        </div>

        {/* timeline */}
        <div className="space-y-2">
          <div
            ref={track} className="relative h-[72px] cursor-pointer touch-none select-none overflow-hidden rounded-xl border border-line bg-white/[0.04]"
            onPointerDown={onTrackDown} onPointerMove={onTrackMove} onPointerUp={() => { trimDrag.current = null; }}
          >
            <div className="absolute inset-0 flex" aria-hidden>
              {thumbs.length
                ? thumbs.map((t, i) => <div key={i} className="h-full flex-1 bg-cover bg-center" style={{ backgroundImage: `url(${t})` }} />)
                : Array.from({ length: THUMBS }).map((_, i) => <div key={i} className="h-full flex-1 animate-pulse border-r border-line/40 bg-white/[0.03]" />)}
            </div>
            {/* dim outside the chosen part */}
            <div className="pointer-events-none absolute inset-y-0 left-0 bg-black/65" style={{ width: pct(start) }} />
            <div className="pointer-events-none absolute inset-y-0 right-0 bg-black/65" style={{ left: pct(end) }} />
            {/* chosen part */}
            <div
              data-drag="range" className="absolute inset-y-0 cursor-grab border-y-2 border-gold active:cursor-grabbing"
              style={{ left: pct(start), width: pct(len) }} title="Drag to move the chosen part"
            />
            {(['start', 'end'] as const).map((k) => (
              <div
                key={k} data-drag={k} role="slider" tabIndex={0}
                aria-label={k === 'start' ? 'Start of the chosen part' : 'End of the chosen part'}
                aria-valuemin={0} aria-valuemax={Math.round(duration * 10) / 10} aria-valuenow={k === 'start' ? start : end}
                aria-valuetext={clock(k === 'start' ? start : end)} onKeyDown={(e) => handleKey(k, e)}
                className={`absolute inset-y-0 z-10 flex w-4 cursor-ew-resize items-center justify-center bg-gold outline-none focus-visible:ring-2 focus-visible:ring-violet ${k === 'start' ? '-translate-x-full rounded-l-lg' : 'rounded-r-lg'}`}
                style={{ left: pct(k === 'start' ? start : end) }}
              >
                <span className="h-6 w-0.5 rounded bg-black/60" aria-hidden />
              </div>
            ))}
            {/* playhead */}
            <div className="pointer-events-none absolute inset-y-0 z-20 w-0.5 bg-white shadow" style={{ left: pct(now) }} aria-hidden />
          </div>
          <div className="relative h-4 text-[10px] text-ink-faint" aria-hidden>
            {ticks.map((t) => <span key={t} className="absolute -translate-x-1/2" style={{ left: pct(t) }}>{clock(t).replace(/\.0$/, '')}</span>)}
          </div>
        </div>

        {/* exact times */}
        <div className="grid gap-3 sm:grid-cols-2">
          {(['start', 'end'] as const).map((k) => (
            <div key={k} className="flex items-end gap-2">
              <label className="flex-1">
                <span className="label">{k === 'start' ? 'Start (s)' : 'End (s)'}</span>
                <input
                  type="number" step={0.1} min={0} max={duration || undefined} className="input font-mono tabular-nums"
                  value={k === 'start' ? start : end}
                  onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v)) seek(k === 'start' ? setStartSafe(v) : setEndSafe(v)); }}
                />
              </label>
              <button
                type="button" className="btn-glass whitespace-nowrap text-xs" disabled={!duration}
                onClick={() => (k === 'start' ? setStartSafe(now) : setEndSafe(now))}
              >
                Set to {clock(now)}
              </button>
            </div>
          ))}
        </div>
        <p className="text-[11px] text-ink-faint">
          Drag the gold handles or the whole part. Arrow keys move a handle by 0.1 s (Shift: 1 s). Click the strip to jump there.
        </p>
      </section>

      {/* ── right: summary + area + go */}
      <aside className="space-y-4">
        <section className="card space-y-3 p-5">
          <h2 className="text-lg font-bold">Source</h2>
          <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-sm">
            <dt className="text-ink-muted">File</dt>
            <dd className="truncate">
              {row.file_name ?? 'Uploaded file'}
            </dd>
            <dt className="text-ink-muted">Length</dt><dd>{duration ? `${duration.toFixed(1)} s` : '…'}</dd>
            <dt className="text-ink-muted">Size</dt><dd>{src ? `${src.w}×${src.h}${vertical ? ' (9:16)' : ''}` : '…'}</dd>
          </dl>
        </section>

        <section className="card space-y-3 p-5">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-bold">Chosen part</h2>
            <span className={`font-mono text-sm tabular-nums ${tooLong ? 'text-danger' : 'text-ink-2'}`}>{len.toFixed(1)} s / {MAX_VIDEO_SEC} s</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-white/10" aria-hidden>
            <div className={`h-full rounded-full ${tooLong ? 'bg-danger' : 'bg-brand'}`} style={{ width: `${Math.min(100, (len / MAX_VIDEO_SEC) * 100)}%` }} />
          </div>
          <p className="text-sm text-ink-2">{clock(start)} → {clock(end)}</p>
          <p className="text-sm">
            <span className="text-ink-muted">Beat: </span>
            {audio === 'loading' ? <span className="text-ink-faint">measuring…</span>
              : !audio ? <span className="text-ink-faint">no sound found</span>
                : bpm ? <b>≈ {Math.round(bpm)} BPM</b> : <span className="text-ink-faint">no clear beat in this part</span>}
          </p>
        </section>

        <section className="card space-y-3 p-5">
          <h2 className="text-lg font-bold">Video area</h2>
          <div role="radiogroup" aria-label="Video area" className="space-y-2 text-sm">
            <label className="flex cursor-pointer items-start gap-2">
              <input type="radio" name="area" className="mt-1 accent-violet" checked={!manual} onChange={() => chooseManual(false)} />
              <span>
                <b>Find it automatically</b>
                <span className="block text-xs text-ink-muted">
                  {vertical ? 'This video is already 9:16: the whole frame is used.' : 'Finds the 9:16 video between bars or blurred sides. If it is not sure, it asks you before Claude runs.'}
                </span>
              </span>
            </label>
            <label className="flex cursor-pointer items-start gap-2">
              <input type="radio" name="area" className="mt-1 accent-violet" checked={manual} onChange={() => chooseManual(true)} disabled={!src} />
              <span>
                <b>I&apos;ll set it</b>
                <span className="block text-xs text-ink-muted">Drag the gold 9:16 box onto the real video. Everything outside it is ignored.</span>
              </span>
            </label>
          </div>
          {manual && box && src && (
            <div className="space-y-2 border-t border-line pt-3">
              <label className="block text-xs text-ink-muted">
                Size: {sizePct}% of the height
                <input
                  type="range" min={30} max={100} value={sizePct} className="mt-1 w-full accent-violet"
                  onChange={(e) => setBox(box916(box[0] + box[2] / 2, box[1] + box[3] / 2, (Number(e.target.value) / 100) * src.h, src.w, src.h))}
                />
              </label>
              <div className="flex flex-wrap gap-2">
                <button type="button" className="btn-glass text-xs" onClick={() => setBox(box916(box[0] + box[2] / 2, src.h / 2, src.h, src.w, src.h))}>Fit height (9:16)</button>
                <button type="button" className="btn-glass text-xs" onClick={() => setBox([0, 0, src.w, src.h])}>Whole frame</button>
                <button type="button" className="btn-glass text-xs" onClick={() => setBox(centred916(src.w, src.h))}>Centre</button>
              </div>
            </div>
          )}
        </section>

        <section className="card space-y-2 p-5">
          <h2 className="text-lg font-bold">Song</h2>
          <label className={`flex items-start gap-2 text-sm ${!sound || silent ? 'opacity-60' : 'cursor-pointer'}`}>
            <input
              type="checkbox" className="mt-1 accent-violet" checked={withSound} disabled={!sound || silent || !!busy}
              onChange={(e) => setKeepSound(e.target.checked)}
            />
            <span>
              <b>Use this video&apos;s own audio as the song</b>
              <span className="block text-xs text-ink-muted">
                {audio === 'loading' ? 'Reading the sound…'
                  : !sound ? 'This video has no sound we can read.'
                    : silent ? 'This part has no sound.'
                      : withSound ? 'The chosen part’s sound becomes the template’s song: no AI song is made. Users can still add their own song.'
                        : 'Off: the template gets a new AI song instead.'}
              </span>
            </span>
          </label>
          {withSound && (
            <p className="text-xs text-gold">⚠ Only use audio you own or have the rights to. Film or label songs can get the app taken down.</p>
          )}
        </section>

        <section className="card p-4">
          <DirectionBox value={direction} onChange={setDirection} disabled={!!busy} id="prepare-direction" />
        </section>

        {error && <p className="text-sm text-danger" role="alert">{error}</p>}
        <button type="button" className="btn-primary w-full py-3 text-base" disabled={!!busy || !src || tooLong || len < MIN_TRIM_SEC - 0.01} onClick={analyze}>
          {busy === 'sound' ? 'Saving the sound…' : busy ? 'Starting…' : 'Analyze this part →'}
        </button>
        <p className="text-center text-[11px] text-ink-faint">Measuring is free. Claude then uses one vision call (plus a repair call if needed).</p>
      </aside>
    </div>
  );
}
