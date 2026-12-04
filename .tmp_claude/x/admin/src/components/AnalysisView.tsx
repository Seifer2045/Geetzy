'use client';

import { useEffect, useState, useTransition } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { deleteAnalysis, getAnalysisStatus, redesignAnalysis, retryAnalysis } from '@/app/(dash)/analyzer/actions';
import { STAGE_LABEL, type AnalysisRow } from '@/lib/analyzer';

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

/** One analysis: live progress while the backend works, then the breakdown, the suggested form and the template JSON. */
export function AnalysisView({ row, videoUrl, sheets }: { row: AnalysisRow; videoUrl: string | null; sheets: { name: string; url: string }[] }) {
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
  const usable = row.status === 'ready' && !!row.movie_json;

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-extrabold tracking-tight">{form?.name ?? row.file_name ?? 'Video analysis'}</h1>
          <p className="text-sm text-ink-muted">{row.file_name}{row.model ? ` · designed by ${row.model}` : ''}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {usable && <Link href={`/templates/new?analysis=${row.id}`} className="btn-primary">Create template from this</Link>}
          {row.status === 'error' && <button type="button" className="btn-primary" disabled={pending} onClick={() => act(() => retryAnalysis(row.id))}>Retry</button>}
          {!working && m && (
            <button
              type="button" className="btn-glass" disabled={pending}
              onClick={() => window.confirm('Let Grok design it again? This uses one more Grok call.') && act(() => redesignAnalysis(row.id))}
            >
              Design again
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

      <div className="grid items-start gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="space-y-3">
          {videoUrl && (
            <video src={videoUrl} controls playsInline className="aspect-[9/16] w-full rounded-2xl border border-line bg-black object-contain" />
          )}
          {m && (
            <div className="grid grid-cols-2 gap-2">
              <Fact label="Length" value={`${m.source.duration.toFixed(1)} s`} />
              <Fact label="Shots" value={String(m.shots.length)} />
              <Fact label="Tempo" value={row.bpm ? `${Math.round(row.bpm)} BPM` : 'unknown'} />
              <Fact label="Source" value={`${m.source.width}×${m.source.height}`} />
              {m.content_box.black_bars && <Fact label="Black bars" value="removed" />}
              {m.cover_frame_skipped && <Fact label="Cover frame" value="skipped" />}
            </div>
          )}
        </aside>

        <div className="min-w-0 space-y-4">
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
              <div className="grid gap-2 sm:grid-cols-3">
                <Fact label="Photos" value={`${form.photos_max} (same as the video)`} />
                <Fact label="Length" value={`${form.duration_sec} s`} />
                <Fact label="Style" value={form.style} />
              </div>
              {form.description && <p className="text-sm text-ink-2">{form.description}</p>}
              <div>
                <p className="label">AI song prompt</p>
                <div className="flex items-start gap-2">
                  <p className="flex-1 rounded-xl border border-line bg-white/[0.04] px-3 py-2 text-sm">{form.song_prompt || '—'}</p>
                  {form.song_prompt && <Copy text={form.song_prompt} label="Copy" />}
                </div>
              </div>
            </section>
          )}

          {json && (
            <section className="card space-y-3 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold">JSON2Video template</h2>
                <Copy text={json} label="Copy JSON" />
              </div>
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
              <summary className="cursor-pointer text-lg font-bold">What Grok looked at ({sheets.length} pictures)</summary>
              <div className="mt-3 space-y-3">
                {sheets.map((s) => (
                  <img key={s.name} src={s.url} alt={s.name} className="w-full rounded-xl border border-line" />
                ))}
              </div>
            </details>
          )}
        </div>
      </div>
    </div>
  );
}
