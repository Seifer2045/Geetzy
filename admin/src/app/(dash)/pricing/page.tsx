import { PricingForm } from '@/components/PricingForm';
import { requireAdmin } from '@/lib/auth';
import type { Offer, OfferRow } from '@/lib/offers';
import { db } from '@/lib/supabase/admin';

export default async function PricingPage() {
  await requireAdmin('super');
  const [offers, subs, posters] = await Promise.all([
    db().from('billing_offers').select('*').order('id', { ascending: false }).limit(20),
    db().from('subscriptions').select('id', { count: 'exact', head: true }).in('status', ['authenticated', 'active', 'pending']).eq('cancel_at_end', false),
    db().from('templates').select('id,thumb_path,occasion').eq('is_active', true).eq('status', 'published').not('thumb_path', 'is', null).limit(12),
  ]);
  const head = (
    <div>
      <h1 className="text-2xl font-extrabold tracking-tight">Plans &amp; pricing</h1>
      <p className="text-sm text-ink-muted">Changes show in the app at once, no app update needed. People who already have a plan keep their old price and credits.</p>
    </div>
  );
  if (offers.error || !offers.data.length) {
    const missing = !offers.error || ['PGRST205', '42P01'].includes(offers.error.code);
    return (
      <div className="space-y-6">
        {head}
        <p className="rounded-xl border border-gold/40 bg-gold/10 p-3 text-sm text-gold">
          {missing ? 'Run the migration 20261229000000_billing_offers.sql in the Supabase SQL editor first, then reload this page.' : offers.error?.message}
        </p>
      </div>
    );
  }

  const ids = [...new Set(offers.data.map((o) => o.created_by as string | null).filter((x): x is string => !!x))];
  const { data: people } = ids.length ? await db().from('profiles').select('id,email').in('id', ids) : { data: [] };
  const email = new Map((people ?? []).map((p) => [p.id as string, p.email as string | null]));
  const rows: OfferRow[] = offers.data.map((o) => ({
    ...(o as Offer), id: o.id, created_at: o.created_at, by: o.created_by ? (email.get(o.created_by) ?? 'Admin') : 'First version',
  }));
  // One cover per occasion, like the app does.
  const seen = new Set<string>();
  const covers = (posters.data ?? [])
    .filter((t) => !seen.has(t.occasion as string) && seen.add(t.occasion as string))
    .slice(0, 3)
    .map((t) => db().storage.from('template-media').getPublicUrl(t.thumb_path as string).data.publicUrl);

  return (
    <div className="space-y-6">
      {head}
      <PricingForm key={rows[0].id} rows={rows} subscribers={subs.count ?? 0} covers={covers} />
    </div>
  );
}
