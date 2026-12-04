import { db } from '@/lib/supabase/admin';
import { requireAdmin } from '@/lib/auth';
import { templateMediaUrl } from '@/lib/storage';
import type { TagRow } from '@/lib/tags';
import { HomeBoard, type HomeItem, type PickTemplate } from '@/components/HomeBoard';

type TplRow = {
  id: string; name: string; thumb_path: string | null; status: string; is_active: boolean; output_type: string;
  color_from: string; color_to: string; custom_price_inr: number | null;
  price_tiers: { price_inr: number } | null; categories: { id: string; name: string; emoji: string | null } | null;
};
const TPL_FIELDS = 'id,name,thumb_path,status,is_active,output_type,color_from,color_to,custom_price_inr,price_tiers(price_inr),categories(id,name,emoji)';

function toPick(t: TplRow): PickTemplate {
  return {
    id: t.id, name: t.name, thumb: templateMediaUrl(t.thumb_path), colors: [t.color_from, t.color_to],
    price: t.custom_price_inr ?? t.price_tiers?.price_inr ?? 0,
    live: t.is_active && t.status === 'published', isPhoto: t.output_type === 'image',
    categoryId: t.categories?.id ?? null,
    category: t.categories ? `${t.categories.emoji ?? ''} ${t.categories.name}`.trim() : '',
  };
}

export default async function HomeScreenPage() {
  await requireAdmin();
  const [homeRes, tagsRes, tplRes, catRes] = await Promise.all([
    db().from('home_templates').select(`id,tag_id,templates(${TPL_FIELDS})`).order('sort_order'),
    db().from('template_tags').select('id,name,tone,emoji,is_active').order('sort_order'),
    db().from('templates').select(TPL_FIELDS).eq('is_active', true).eq('status', 'published').order('sort_order').limit(400),
    db().from('categories').select('id,name,emoji').eq('is_active', true).order('sort_order'),
  ]);
  for (const r of [homeRes, tagsRes, tplRes, catRes]) if (r.error) throw new Error(r.error.message);

  const home: HomeItem[] = (homeRes.data ?? [])
    .filter((h) => h.templates)
    .map((h) => ({ id: h.id, tagId: h.tag_id, template: toPick(h.templates as unknown as TplRow) }));
  const templates = ((tplRes.data ?? []) as unknown as TplRow[]).map(toPick);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Home screen</h1>
        <p className="text-sm text-ink-muted">
          The templates on the app&apos;s Home screen, shown as a 2-column grid in this order. Drag ⠿ to reorder and give each
          one a tag. Changes reach the app within about a minute.
        </p>
      </div>
      <HomeBoard
        home={home}
        tags={(tagsRes.data ?? []) as TagRow[]}
        templates={templates}
        categories={(catRes.data ?? []).map((c) => ({ id: c.id, label: `${c.emoji ?? ''} ${c.name}`.trim() }))}
      />
    </div>
  );
}
