import Link from 'next/link';
import { requireAdmin } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import { dateTime } from '@/lib/format';
import { AnalyzerUpload } from '@/components/AnalyzerUpload';
import type { AnalysisStatus, SuggestedForm } from '@/lib/analyzer';

const PILL: Record<AnalysisStatus, string> = {
  queued: 'text-gold border-gold/40', running: 'text-violet border-violet/50', ready: 'text-ok border-ok/40', error: 'text-danger border-danger/40',
};

export default async function AnalyzerPage() {
  await requireAdmin();
  const { data, error } = await db().from('video_analyses')
    .select('id,status,stage,file_name,duration_sec,bpm,form,validation_errors,created_at')
    .order('created_at', { ascending: false }).limit(50);
  const missingTable = !!error && /video_analyses/.test(error.message);
  if (error && !missingTable) throw new Error(error.message);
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
                    <Link href={`/analyzer/${r.id}`} className="font-semibold text-ink hover:underline">{r.file_name ?? 'video'}</Link>
                    <span className="block text-xs text-ink-faint">
                      {r.duration_sec ? `${Number(r.duration_sec).toFixed(1)} s` : ''}{r.bpm ? ` · ${Math.round(Number(r.bpm))} BPM` : ''}
                    </span>
                  </td>
                  <td className="td">
                    <span className={`pill ${PILL[r.status as AnalysisStatus] ?? ''}`}>{r.status}</span>
                    {r.status === 'ready' && problems > 0 && <span className="ml-2 text-xs text-gold">{problems} to fix</span>}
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
