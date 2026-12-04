'use client';

import { useEffect, useState, useTransition } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  confirmCrop, deleteAnalysis, getAnalysisStatus, recropAnalysis, redesignAnalysis, retrimAnalysis, retryAnalysis,
} from '@/app/(dash)/analyzer/actions';
import { AREA_METHOD, AREA_SURE, STAGE_LABEL, clock, isShotstack, templateStats, type AnalysisRow } from '@/lib/analyzer';
import { templateMediaUrl } from '@/lib/storage';
import { DirectionBox } from './DirectionBox';
import { CropEditor } from './CropEditor';
import { PrepareEditor } from './PrepareEditor';

const POLL_MS = 4000;

function Copy({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button" className="btn-glass"
      onClick={async () => { await navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1500); }}
    >
      {done ? 'Copied' : label}
    </button>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-white/[0.03] px-3 py-2">
      <p className="text-[11px] uppercase tracking-wider text-ink-faint">{label}</p>
      <p className="text-sm font-semibold">{value}</p>
    </div>
  );
}

/** One analysis: live progress while the backend works, then the breakdown, the suggested form and the Shotstack template JSON. */
export function AnalysisView({ row, videoUrl, sheets, frameUrl }: {
  row: AnalysisRow; videoUrl: string | null; sheets: { name: string; url: string }[]; frameUrl: string | null;
}) {
  const router = useRouter();
  const [error, setError] = useState('');
  const [pending, start] = useTransition();
  const working = row.status === 'queued' || row.status === 'running';

  // Poll a tiny status read; reload the page data when the stage or status moves on.
  useEffect(() => {
    if (!working) return;
    const timer = setInterval(async () => {
      const s = await getAnalysisStatus(row.id);
      if (s && (s.status !== row.status || s.stage !== row.stage)) router.refresh();
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [working, row.id, row.status, row.stage, router]);

  const act = (fn: () => Promise<{ ok?: boolean; error?: string }>, after?: () => void) => {
    setError('');
    start(async () => {
      const res = await fn();
      if (res.error) setError(res.error);
      else (after ?? (() => router.refresh()))();
    });
  };

  const m = row.measurements;
  const b = row.breakdown ?? {};
  const form = row.form;
  const json = row.movie_json ? JSON.stringify(row.movie_json, null, 2) : '';
  const problems = row.validation_errors ?? [];
  const shotstack = isShotstack(row.movie_json);
  const oldFormat = !!row.movie_json && !shotstack; // made before the switch to Shotstack (JSON2Video "scenes")
  const stats = shotstack ? templateStats(row.movie_json as Parameters<typeof templateStats>[0]) : null;
  const usable = row.status === 'ready' && shotstack;
  const [direction, setDirection] = useState(row.direction ?? '');
  useEffect(() => { setDirection(row.direction ?? ''); }, [row.direction]);
  const directionChanged = direction.trim() !== (row.direction ?? '').trim();
  const waitingForArea = row.stage === 'crop' && row.status === 'ready';
  const area = m?.content_box;
  const preparing = row.stage === 'prepare' && row.status === 'ready';
  const measured = !!m && !preparing;
  const trimLabel = row.trim_end != null
    ? `${clock(row.trim_start ?? 0)} → ${clock(row.trim_end)}${row.source_duration ? ` of ${row.source_duration.toFixed(0)} s` : ''}` : '';
  const areaLabel = !area ? '' : area.method === 'manual' ? 'set by you'
    : area.method === 'full' || !area.black_bars ? 'whole frame' : `${AREA_METHOD[area.method ?? 'bars'] ?? 'bars'} removed`;

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-extrabold tracking-tight">
            {preparing ? 'Choose the part to copy' : form?.name ?? row.file_name ?? 'Video analysis'}
          </h1>
          <p className="truncate text-sm text-ink-muted">
            {row.file_name}
            {row.model && measured ? ` · designed by ${row.model}` : ''}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {usable && <Link href={`/templates/new?analysis=${row.id}`} className="btn-primary">Create template from this</Link>}
          {row.status === 'error' && <button type="button" className="btn-primary" disabled={pending} onClick={() => act(() => retryAnalysis(row.id))}>Retry</button>}
          {!working && measured && row.video_path && (
            <button
              type="button" className="btn-glass" disabled={pending}
              onClick={() => window.confirm('Choose a different part or area? The current result is removed (the video stays).') && act(() => retrimAnalysis(row.id))}
            >
              Trim again
            </button>
          )}
          {!working && (
            <button
              type="button" className="btn-danger" disabled={pending}
              onClick={() => window.confirm('Delete this analysis and its video?') && act(() => deleteAnalysis(row.id), () => router.push('/analyzer'))}
            >
              Delete
            </button>
          )}
        </div>
      </header>

      {error && <p className="text-sm text-danger" role="alert">{error}</p>}

      {working && (
        <section className="card flex items-center gap-3 p-4" aria-live="polite">
          <span className="h-3 w-3 animate-pulse rounded-full bg-violet" aria-hidden />
          <p className="text-sm">{row.status === 'queued' && row.stage === 'analyze' ? 'Waiting for the backend…' : STAGE_LABEL[row.stage]}</p>
          <span className="ml-auto text-xs text-ink-faint">Usually 1–3 minutes. You can leave this page.</span>
        </section>
      )}
      {row.status === 'error' && row.error && (
        <section className="card border-danger/40 p-4 text-sm text-danger">{row.error}</section>
      )}
      {row.status === 'ready' && row.error && <section className="card p-4 text-sm text-gold">{row.error}</section>}
      {oldFormat && !working && (
        <section className="card border-gold/40 p-4 text-sm text-gold" role="status">
          This result was made before Geetzy switched to Shotstack, so its template is in the old JSON2Video format and cannot be used.
          Press <b>Design again</b> below to get a Shotstack version (one Claude call; the measurements are kept).
        </section>
      )}
      {waitingForArea && (
        <section className="card border-gold/40 p-4 text-sm text-gold" role="status">
          Check the video area before Claude designs it (nothing has been spent yet). The analyzer was not sure where the real video is
          {area?.method === 'full' ? ': this file is not vertical and no 9:16 part was found.' : '.'} Move the box onto the video on the left, then confirm.
        </section>
      )}

      {preparing && videoUrl && <PrepareEditor row={row} videoUrl={videoUrl} />}
      {preparing && !videoUrl && <section className="card p-4 text-sm text-danger">The video file is missing. Delete this and add it again.</section>}

      {!preparing && (
      <div className="grid items-start gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="space-y-3">
          {videoUrl && (
            <video
              src={row.trim_end != null ? `${videoUrl}#t=${row.trim_start ?? 0},${row.trim_end}` : videoUrl} controls playsInline
              className="aspect-[9/16] w-full rounded-2xl border border-line bg-black object-contain"
            />
          )}
          {m && (
            <div className="grid grid-cols-2 gap-2">
              <Fact label="Length" value={`${m.source.duration.toFixed(1)} s`} />
              {trimLabel && <Fact label="Part" value={trimLabel} />}
              <Fact label="Shots" value={String(m.shots.length)} />
              <Fact label="Tempo" value={row.bpm ? `${Math.round(row.bpm)} BPM` : 'unknown'} />
              <Fact label="Source" value={`${m.source.width}×${m.source.height}`} />
              <Fact label="Video area" value={areaLabel} />
              {m.cover_frame_skipped && <Fact label="Cover frame" value="skipped" />}
            </div>
          )}
          {m && area && frameUrl && !working && (
            <details className="card p-3" open={waitingForArea || (area.confidence ?? 1) < AREA_SURE}>
              <summary className="cursor-pointer text-sm font-bold">Video area {waitingForArea && <span className="pill ml-1 text-gold">check</span>}</summary>
              <div className="mt-2">
                <CropEditor
                  frameUrl={frameUrl} srcW={m.source.width} srcH={m.source.height} area={area} waiting={waitingForArea} busy={pending}
                  onConfirm={() => act(() => confirmCrop(row.id))}
                  onApply={(box) => act(() => recropAnalysis(row.id, box))}
                />
              </div>
            </details>
          )}
        </aside>

        <div className="min-w-0 space-y-4">
          {measured && !waitingForArea && (
            <section className="card space-y-3 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold">Directions for Claude</h2>
                <span className="text-xs text-ink-faint">
                  {row.direction ? 'Used for this result' : 'None were given for this result'}
                </span>
              </div>
              {b.directions_followed && row.direction && (
                <p className="rounded-xl border border-line bg-white/[0.04] px-3 py-2 text-sm text-ink-2">
                  <span className="text-ink-muted">Claude: </span>{b.directions_followed}
                </p>
              )}
              <DirectionBox value={direction} onChange={setDirection} disabled={working || pending} id="result-direction" />
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button" className={oldFormat || directionChanged ? 'btn-primary' : 'btn-glass'} disabled={working || pending}
                  onClick={() => window.confirm(`Let Claude write the Shotstack template again${direction.trim() ? ' with these directions' : ''}? This uses one more Claude call (the measurements are kept).`)
                    && act(() => redesignAnalysis(row.id, direction))}
                >
                  {direction.trim() ? 'Design again with these directions' : 'Design again'}
                </button>
                {directionChanged && <span className="text-xs text-gold">Changed: press the button to use them.</span>}
              </div>
            </section>
          )}

          {(b.summary || b.made_with) && (
            <section className="card space-y-2 p-5">
              <h2 className="text-lg font-bold">What it is</h2>
              {b.summary && <p className="text-sm text-ink-2">{b.summary}</p>}
              {b.made_with && <p className="text-sm"><span className="text-ink-muted">Made with: </span>{b.made_with}</p>}
              {b.music && <p className="text-sm"><span className="text-ink-muted">Music: </span>{b.music}</p>}
            </section>
          )}

          {(b.shots?.length || m?.shots.length) ? (
            <section className="card overflow-x-auto">
              <h2 className="px-5 pt-5 text-lg font-bold">Shot by shot</h2>
              <table className="mt-2 w-full min-w-[560px]">
                <thead className="border-b border-line"><tr><th className="th">#</th><th className="th">Time</th><th className="th">On screen</th><th className="th">How it moves</th></tr></thead>
                <tbody>
                  {(b.shots?.length ? b.shots : (m?.shots ?? []).map((s) => ({
                    n: s.n, start: s.start, end: s.end, what: s.promo ? 'App promo card (left out)' : '—',
                    how: `${s.enter} → ${s.exit}${s.pops.length ? `, ${s.pops.length} pop-ins` : ''}${s.motion.kind !== 'static' ? `, ${s.motion.kind}` : ''}`,
                  }))).map((s) => (
                    <tr key={s.n} className="border-b border-line last:border-0">
                      <td className="td">{s.n}</td>
                      <td className="td whitespace-nowrap">{Number(s.start).toFixed(2)}–{Number(s.end).toFixed(2)} s</td>
                      <td className="td">{s.what}</td>
                      <td className="td">{s.how}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ) : null}

          {(b.text?.length || b.left_out?.length || b.notes?.length) ? (
            <section className="card space-y-3 p-5">
              {b.text?.length ? (
                <div>
                  <h3 className="font-bold">Text on screen</h3>
                  <ul className="mt-1 space-y-1 text-sm text-ink-2">
                    {b.text.map((t, i) => (
                      <li key={i}>“{t.text}”{t.font_guess ? ` · ${t.font_guess}` : ''}{t.where ? ` · ${t.where}` : ''}{t.when ? ` · ${t.when}` : ''}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {b.left_out?.length ? (
                <div><h3 className="font-bold">Left out</h3><ul className="mt-1 list-disc pl-5 text-sm text-ink-2">{b.left_out.map((t, i) => <li key={i}>{t}</li>)}</ul></div>
              ) : null}
              {b.notes?.length ? (
                <div><h3 className="font-bold">Check these</h3><ul className="mt-1 list-disc pl-5 text-sm text-ink-2">{b.notes.map((t, i) => <li key={i}>{t}</li>)}</ul></div>
              ) : null}
            </section>
          ) : null}

          {form && (
            <section className="card space-y-3 p-5">
              <h2 className="text-lg font-bold">Suggested template settings</h2>
              <div className="grid gap-2 sm:grid-cols-2">
                <Fact label="Photos" value={`${form.photos_max} (same as the video)`} />
                <Fact label="Length" value={`${form.duration_sec} s`} />
              </div>
              {form.description && <p className="text-sm text-ink-2">{form.description}</p>}
              {row.audio_path ? (
                <div className="space-y-1.5">
                  <p className="label">Song: the video&apos;s own audio</p>
                  <audio controls preload="none" src={templateMediaUrl(row.audio_path) ?? undefined} className="w-full" />
                  <p className="text-xs text-ink-muted">
                    The template uses this sound as its song (Same song for all → Use a song file). No AI song is made; users can still add their own.
                  </p>
                </div>
              ) : (
                <div>
                  <p className="label">AI song prompt</p>
                  <div className="flex items-start gap-2">
                    <p className="flex-1 rounded-xl border border-line bg-white/[0.04] px-3 py-2 text-sm">{form.song_prompt || '—'}</p>
                    {form.song_prompt && <Copy text={form.song_prompt} label="Copy" />}
                  </div>
                </div>
              )}
            </section>
          )}

          {json && oldFormat && (
            <details className="card p-5">
              <summary className="cursor-pointer text-lg font-bold">Old JSON2Video design (not usable)</summary>
              <textarea readOnly value={json} rows={12} className="input mt-3 font-mono text-xs" spellCheck={false} />
            </details>
          )}

          {json && shotstack && stats && (
            <section className="card space-y-3 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold">Shotstack template</h2>
                <Copy text={json} label="Copy JSON" />
              </div>
              <div className="grid gap-2 sm:grid-cols-4">
                <Fact label="Tracks" value={String(stats.tracks)} />
                <Fact label="Clips" value={String(stats.clips)} />
                <Fact label="Photo slots" value={String(stats.photos)} />
                <Fact label="Length" value={`${stats.length} s`} />
              </div>
              {stats.fonts.length > 0 && <p className="text-xs text-ink-muted">Google Fonts: {stats.fonts.join(', ')}</p>}
              <p className="text-xs text-ink-faint">
                Shotstack Edit JSON. For every gift the placeholders ({'{{photo_1}}'}, {'{{name}}'}, {'{{audio}}'} …) are swapped for the
                user&apos;s photos, names and song, and the timeline is stretched to the template length. The first track is drawn on top.
                You can paste it into Shotstack Studio to adjust it, then back into the template form.
              </p>
              {problems.length === 0 ? (
                <p className="text-sm text-ok">Passes the checker. Press “Create template from this”, pick a category and price, save, then make the preview.</p>
              ) : (
                <div className="rounded-xl border border-gold/40 bg-gold/10 p-3 text-sm text-gold">
                  <p className="font-semibold">The checker still finds {problems.length} problem{problems.length > 1 ? 's' : ''}:</p>
                  <ul className="mt-1 list-disc pl-5">{problems.slice(0, 6).map((p, i) => <li key={i}>{p}</li>)}</ul>
                  <p className="mt-1">Open it in the template form and use “Fix with AI”, or edit by hand.</p>
                </div>
              )}
              <textarea readOnly value={json} rows={16} className="input font-mono text-xs" spellCheck={false} />
            </section>
          )}

          {sheets.length > 0 && (
            <details className="card p-5">
              <summary className="cursor-pointer text-lg font-bold">What Claude looked at ({sheets.length} pictures)</summary>
              <div className="mt-3 space-y-3">
                {sheets.map((s) => (
                  <img key={s.name} src={s.url} alt={s.name} className="w-full rounded-xl border border-line" />
                ))}
              </div>
            </details>
          )}
        </div>
      </div>
      )}
    </div>
  );
}
