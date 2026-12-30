import Link from 'next/link';
import { requireAdmin } from '@/lib/auth';
import { BASE_ROUTES, type CampaignRow } from '@/lib/notifications';
import { templateMediaUrl } from '@/lib/storage';
import { db } from '@/lib/supabase/admin';
import { videoCredits } from '@/lib/videoCredits';
import { NotificationComposer, type ComposerInitial } from '@/components/NotificationComposer';

type Props = { searchParams: Promise<{ from?: string }> };

export default async function NewNotificationPage({ searchParams }: Props) {
  const admin = await requireAdmin();
  const { from } = await searchParams;
  const [tplRes, catRes, fromRes] = await Promise.all([
    db().from('templates').select('id,name').eq('is_active', true).eq('status', 'published').order('sort_order').limit(300),
    db().from('categories').select('slug,name').eq('is_active', true).order('sort_order'),
    from && /^[0-9a-f-]{36}$/.test(from) ? db().from('campaigns').select('*').eq('id', from).maybeSingle() : Promise.resolve({ data: null }),
  ]);
  const routes = [
    ...BASE_ROUTES,
    ...(catRes.data ?? []).map((c) => ({ value: `/create/templates?occasion=${c.slug}`, label: `Category: ${c.name}` })),
    ...(tplRes.data ?? []).map((t) => ({ value: `/create/template/${t.id}`, label: `Template: ${t.name}` })),
  ];

  // "Send a copy": start from an earlier message (not its time, end date or one-user pick).
  const src = fromRes.data as CampaignRow | null;
  let initial: ComposerInitial | undefined;
  if (src) {
    let userEmail: string | null = null;
    if (src.audience.type === 'user' && src.audience.user_id) {
      const { data } = await db().from('profiles').select('email').eq('id', src.audience.user_id).maybeSingle();
      userEmail = data?.email ?? null;
    }
    initial = { campaign: src, imageUrl: templateMediaUrl(src.image_path), userEmail };
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <Link href="/notifications" className="text-sm text-ink-muted hover:text-ink">← Notifications</Link>
          <h1 className="text-2xl font-extrabold tracking-tight">{src ? 'Send a copy' : 'New notification'}</h1>
        </div>
      </div>
      <NotificationComposer routes={routes} adminEmail={admin.email} perVideo={await videoCredits()} initial={initial} />
    </div>
  );
}
