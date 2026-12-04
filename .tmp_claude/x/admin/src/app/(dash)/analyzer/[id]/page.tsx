import Link from 'next/link';
import { notFound } from 'next/navigation';
import { requireAdmin } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import { ANALYZER_BUCKET, type AnalysisRow } from '@/lib/analyzer';
import { AnalysisView } from '@/components/AnalysisView';

const SIGNED_SEC = 60 * 60;

export default async function AnalysisPage({ params }: { params: Promise<{ id: string }> }) {
  await requireAdmin();
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/.test(id)) notFound();
  const { data } = await db().from('video_analyses').select('*').eq('id', id).maybeSingle();
  if (!data) notFound();
  const row = data as AnalysisRow;

  // Private bucket: short-lived links for the video and the contact sheets Grok looked at.
  const store = db().storage.from(ANALYZER_BUCKET);
  const [video, sheets] = await Promise.all([
    store.createSignedUrl(row.video_path, SIGNED_SEC),
    row.sheet_paths?.length ? store.createSignedUrls(row.sheet_paths, SIGNED_SEC) : Promise.resolve({ data: [] }),
  ]);
  const sheetUrls = (sheets.data ?? [])
    .map((s, i) => ({ name: row.sheet_paths[i]?.split('/').pop() ?? '', url: s.signedUrl }))
    .filter((s): s is { name: string; url: string } => !!s.url);

  return (
    <div className="space-y-4">
      <Link href="/analyzer" className="text-sm text-ink-muted hover:text-ink">← Video analyzer</Link>
      <AnalysisView row={row} videoUrl={video.data?.signedUrl ?? null} sheets={sheetUrls} />
    </div>
  );
}
