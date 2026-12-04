import Link from 'next/link';
import { requireAdmin } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import { TemplateStudio } from '@/components/TemplateStudio';
import { EMPTY_TEMPLATE, type TemplateData } from '@/lib/templateData';
import { isShotstack, type SuggestedForm } from '@/lib/analyzer';
import { templateMediaUrl } from '@/lib/storage';
import type { LayoutOption } from '@/components/LayoutPicker';

type Props = { searchParams: Promise<{ type?: string; cat?: string; analysis?: string }> };

export const maxDuration = 120; // Fix with AI (server action on this page) can take a minute

export default async function NewTemplate({ searchParams }: Props) {
  await requireAdmin();
  const sp = await searchParams;
  const type = sp.type === 'image' ? 'image' : 'song_video';
  const [cats, tiers, layouts] = await Promise.all([
    db().from('categories').select('id,name,emoji').eq('output_type', type).order('sort_order'),
    db().from('price_tiers').select('id,price_inr').eq('active', true).order('price_inr'),
    db().from('layouts').select('id,name,kind,slots,photo_count').order('sort_order'),
  ]);
  const isImage = type === 'image';

  // "Create template from this" on a finished Video analyzer result: start with its design, photo count, length and song prompt.
  let start: TemplateData = { ...EMPTY_TEMPLATE, category_id: sp.cat ?? '', song_mode: isImage ? 'none' : 'ai' };
  let fromAnalysis: string | null = null;
  let oldAnalysis = false; // made before the switch to Shotstack: its design cannot be used
  let originalAudio: string | null = null; // the reference video's own sound = the shared song (no AI song)
  if (!isImage && sp.analysis && /^[0-9a-f-]{36}$/.test(sp.analysis)) {
    const { data: a } = await db().from('video_analyses').select('file_name,form,movie_json,status,audio_path').eq('id', sp.analysis).maybeSingle();
    const f = a?.form as SuggestedForm | null;
    oldAnalysis = !!a?.movie_json && !isShotstack(a.movie_json);
    if (a?.movie_json && f && !oldAnalysis) {
      fromAnalysis = a.file_name ?? 'the analysed video';
      originalAudio = a.audio_path ?? null;
      const hasFree = (layouts.data ?? []).some((l) => l.id === 'free');
      start = {
        ...start, name: f.name.slice(0, 60), description: f.description.slice(0, 300),
        photos_min: f.photos_min, photos_max: f.photos_max, duration_sec: f.duration_sec,
        song_prompt: f.song_prompt, movie_json: JSON.stringify(a.movie_json, null, 2),
        ...(originalAudio
          ? { song_mode: 'fixed', song_source: 'file' as const, default_song_path: originalAudio, default_song_start_sec: 0 }
          : { song_mode: 'ai' }),
        layout_id: hasFree ? 'free' : start.layout_id,
      };
    }
  }
  return (
    <div className="space-y-4">
      <Link href={isImage ? '/photo-templates' : '/templates'} className="text-sm text-ink-muted hover:text-ink">← Back</Link>
      <h1 className="text-2xl font-extrabold tracking-tight">New {isImage ? 'photo' : 'video'} template</h1>
      {oldAnalysis && (
        <p className="card border-gold/40 p-3 text-sm text-gold">
          That Video analyzer result has an old (JSON2Video) design. Open it and press <b>Design again</b> to get a Shotstack version first.
        </p>
      )}
      {fromAnalysis && (
        <p className="card p-3 text-sm text-ink-2">
          Filled in from the Video analyzer ({fromAnalysis}). Pick a category and a price, {originalAudio ? 'listen to the song (the video’s own audio)' : 'check the song prompt'}, then Save and make the preview.
        </p>
      )}
      <TemplateStudio
        t={start}
        categories={cats.data ?? []}
        tiers={tiers.data ?? []}
        layouts={(layouts.data ?? []) as LayoutOption[]}
        isImage={isImage}
        canDelete={false}
        studio={null}
        songUrl={templateMediaUrl(originalAudio)}
        songFileLabel={originalAudio ? 'Original audio of the reference video' : null}
        artUrl={null}
      />
    </div>
  );
}
