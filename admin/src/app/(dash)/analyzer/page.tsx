import Link from 'next/link';
import { requireAdmin } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import { dateTime } from '@/lib/format';
import { AnalyzerUpload } from '@/components/AnalyzerUpload';
import { clock, type AnalysisStatus, type SuggestedForm } from '@/lib/analyzer';

const PILL: Record<AnalysisStatus, string> = {
  queued: 'text-gold border-gold/40', running: 'text-violet border-violet/50', ready: 'text-ok border-ok/40', error: 'text-danger border-danger/40',
};

export default async function AnalyzerPage() {
  await requireAdmin();
  const { data, error } = await db().from('video_analyses')
    .select('id,status,stage,file_name,duration_sec,trim_start,trim_end,bpm,form,validation_errors,created_at')
    .order('created_at', { ascending: false }).limit(50);
  const missingTable = !!error && /video_analyses/.test(error.message);
  const missingColumns = !!error && !missingTable && /column|trim_|source_duration/.test(error.message);
  if (error && !missingTable && !missingColumns) throw new Error(error.message);
  const rows = data ?? [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Video analyzer</h1>
        <p className="text-sm text-ink-muted">Reverse engineer a video into a ready-to-use template.</p>
      </div>

      {missingTable && (
        <p className="card p-4 text-sm text-danger">
          Run the Supabase migration <code>20261202000000_video_analyzer.sql</code> first (see docs/ADMIN_SETUP.md).
        </p>
      )}

      {missingColumns && (
        <p className="card p-4 text-sm text-danger">
          Run the Supabase migration <code>20261204000000_analyzer_link_trim.sql</code> first (trim + crop).
        </p>
      )}

      <AnalyzerUpload />

      <section className="card overflow-x-auto">
        <table className="w-full min-w-[640px]">
          <thead className="border-b border-line">
            <tr><th className="th">Video</th><th className="th">Status</th><th className="th">Template</th><th className="th">Photos</th><th className="th">Uploaded</th></tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr><td className="td text-ink-muted" colSpan={5}>No videos analysed yet.</td></tr>
            )}
            {rows.map((r) => {
              const form = r.form as SuggestedForm | null;
              const problems = (r.validation_errors as string[] | null)?.length ?? 0;
              return (
                <tr key={r.id} className="border-b border-line last:border-0 hover:bg-white/[0.03]">
                  <td className="td">
                    <Link href={`/analyzer/${r.id}`} className="block max-w-[280px] truncate font-semibold text-ink hover:underline">
                      {r.file_name ?? 'video'}
                    </Link>
                    <span className="block text-xs text-ink-faint">
                      {r.trim_end != null ? `${clock(Number(r.trim_start ?? 0))}–${clock(Number(r.trim_end))}` : r.duration_sec ? `${Number(r.duration_sec).toFixed(1)} s` : ''}
                      {r.bpm ? ` · ${Math.round(Number(r.bpm))} BPM` : ''}
                    </span>
                  </td>
                  <td className="td">
                    <span className={`pill ${r.stage === 'prepare' && r.status === 'ready' ? PILL.queued : PILL[r.status as AnalysisStatus] ?? ''}`}>
                      {r.stage === 'prepare' && r.status === 'ready' ? 'needs trim' : r.status}
                    </span>
                    {r.status === 'ready' && r.stage === 'crop' && <span className="ml-2 text-xs text-gold">check the video area</span>}
                    {r.status === 'ready' && r.stage === 'done' && problems > 0 && <span className="ml-2 text-xs text-gold">{problems} to fix</span>}
                    {r.status === 'ready' && r.stage === 'done' && form && form.movie_format !== 'shotstack' && (
                      <span className="ml-2 text-xs text-gold" title="Made before the switch to Shotstack: open it and press Design again">old format</span>
                    )}
                  </td>
                  <td className="td">{form?.name ?? '—'}</td>
                  <td className="td">{form?.photos_max ?? '—'}</td>
                  <td className="td whitespace-nowrap">{dateTime(r.created_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
    </div>
  );
}
