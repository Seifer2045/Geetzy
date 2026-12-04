import Link from 'next/link';
import { db } from '@/lib/supabase/admin';
import { requireAdmin } from '@/lib/auth';
import { TagForm } from '@/components/TagForm';
import { TagSortable } from '@/components/TagSortable';
import type { TagRow } from '@/lib/tags';

export default async function TagsPage() {
  await requireAdmin();
  const [tagsRes, usesRes] = await Promise.all([
    db().from('template_tags').select('id,name,tone,emoji,is_active').order('sort_order'),
    db().from('home_templates').select('tag_id').not('tag_id', 'is', null),
  ]);
  if (tagsRes.error) throw new Error(tagsRes.error.message);
  const uses = new Map<string, number>();
  for (const r of usesRes.data ?? []) uses.set(r.tag_id as string, (uses.get(r.tag_id as string) ?? 0) + 1);
  const tags = (tagsRes.data ?? []).map((t) => ({ ...t, uses: uses.get(t.id) ?? 0 })) as TagRow[];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Tags</h1>
        <p className="text-sm text-ink-muted">
          The badges on the app&apos;s Home screen cards (Trending, New, …). Give a template its tag on the{' '}
          <Link href="/home-screen" className="underline">Home screen</Link> page. Drag ⠿ to change the order in the tag menu;
          “Show” off hides the badge in the app without removing it from templates.
        </p>
      </div>
      {tags.length > 0 ? <TagSortable tags={tags} /> : <p className="text-sm text-ink-muted">No tags yet. Add the first one below.</p>}
      <section className="card p-4">
        <h2 className="mb-3 text-sm font-semibold text-ink-2">New tag</h2>
        <TagForm />
      </section>
    </div>
  );
}
