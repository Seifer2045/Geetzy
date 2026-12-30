import Link from 'next/link';
import { Suspense } from 'react';
import { unstable_cache } from 'next/cache';
import { requireAdmin } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import { dateTime, inr, num, usd } from '@/lib/format';
import { StatCard } from '@/components/StatCard';
import { BarChart } from '@/components/BarChart';
import { RefreshOverview } from '@/components/RefreshOverview';
import { SkelBlock, SkelCards, SkelTable } from '@/components/Skeleton';

const timeOnly = (iso: string) =>
  new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' }).format(new Date(iso));

type Overview = {
  users_total: number; users_7d: number; gifts_total: number; gifts_today: number; gifts_7d: number;
  gifts_30d: number; paid_total: number; failed_total: number; revenue_total: number; revenue_30d: number;
  ai_cost_30d_usd: number; credit_holders: number; in_progress: number;
};

type BillingStats = { trials: number; subscribers: number; revenue_live: number; revenue_test: number };

// The daily stats are counted HERE, when an admin opens the Overview (no hourly cron since 2026-12-05):
// admin_refresh_stats() + 3 tiny reads, cached 60 s (tag 'overview') → the DB is hit at most once a minute.
// "Refresh" (RefreshOverview → refreshOverview action) drops the cache for fresh numbers right away.
const load = unstable_cache(
  async () => {
    const supabase = db();
    const refreshed = await supabase.rpc('admin_refresh_stats');
    if (refreshed.error) console.error('admin_refresh_stats failed (migration 20261222 applied?)', refreshed.error.message);
    const since = new Date(Date.now() - 30 * 86400_000).toISOString().slice(0, 10);
    const [ov, series, failures, billing] = await Promise.all([
      supabase.rpc('admin_overview'),
      supabase.from('daily_stats').select('day,gifts,new_users,revenue_inr').gte('day', since).order('day'),
      supabase.from('gifts').select('id,code,error,updated_at,template_id').eq('status', 'failed')
        .order('updated_at', { ascending: false }).limit(5),
      supabase.rpc('admin_billing_stats'), // null before migration 20261228000000_credits.sql
    ]);
    const byDay = new Map((series.data ?? []).map((r) => [String(r.day), Number(r.gifts ?? 0)]));
    const days = Array.from({ length: 30 }, (_, i) => {
      const day = new Date(Date.now() - (29 - i) * 86400_000).toISOString().slice(0, 10);
      return { label: day, value: byDay.get(day) ?? 0 };
    });
    return {
      ov: (ov.data ?? {}) as Overview,
      series: days,
      failures: failures.data ?? [],
      billing: (billing.data ?? null) as BillingStats | null,
      updatedAt: new Date().toISOString(),
    };
  },
  ['overview'],
  { revalidate: 60, tags: ['overview'] },
);

export default async function Overview() {
  await requireAdmin(); // own check: a page must not rely only on the shared layout's check
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold tracking-tight">Overview</h1>
      {/* The title shows at once; the numbers stream in (the first open after a minute recounts the day's stats). */}
      <Suspense fallback={<OverviewSkeleton />}>
        <OverviewBody />
      </Suspense>
    </div>
  );
}

function OverviewSkeleton() {
  return (
    <div className="space-y-6" role="status" aria-label="Loading">
      <SkelCards n={9} />
      <SkelBlock h="h-56" />
      <SkelTable rows={5} cols={4} />
    </div>
  );
}

async function OverviewBody() {
  const { ov, series, failures, billing, updatedAt } = await load();
  return (
    <div className="space-y-6">
      <div className="-mt-3 flex justify-end">
        <RefreshOverview updated={timeOnly(updatedAt)} />
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Total users" value={num(ov.users_total)} hint={`+${num(ov.users_7d)} this week`} />
        <StatCard label="Plans running" value={billing ? num(billing.subscribers + billing.trials) : '—'}
          hint={billing ? `${num(billing.subscribers)} monthly · ${num(billing.trials)} on trial` : 'needs the credits migration'} />
        <StatCard label="Videos made" value={num(ov.gifts_total)} hint={`${num(ov.gifts_today)} today · ${num(ov.gifts_7d)} in 7d`} />
        <StatCard label="In progress now" value={num(ov.in_progress)} hint={`${num(ov.failed_total)} failed overall`} />
        <StatCard label="HD unlocked" value={num(ov.paid_total)} hint="paid, free or with credits" />
        <StatCard label="Plan revenue (Razorpay)" value={billing ? inr(billing.revenue_live) : '—'} hint={billing?.revenue_test ? `+ ${inr(billing.revenue_test)} test payments` : undefined} accent />
        <StatCard label="Video sales (all time)" value={inr(ov.revenue_total)} hint={`${inr(ov.revenue_30d)} in 30d`} accent />
        <StatCard label="Videos (30 days)" value={num(ov.gifts_30d)} />
        <StatCard label="AI cost (30 days, est.)" value={usd(ov.ai_cost_30d_usd)} />
      </div>

      <section className="card p-4">
        <h2 className="mb-3 text-sm font-semibold text-ink-2">Videos per day (last 30 days)</h2>
        <BarChart data={series} />
      </section>

      <section className="card overflow-x-auto">
        <h2 className="px-4 pt-4 text-sm font-semibold text-ink-2">Latest failures</h2>
        <table className="w-full min-w-[640px]">
          <thead><tr><th className="th">Gift</th><th className="th">Template</th><th className="th">Error</th><th className="th">When</th></tr></thead>
          <tbody>
            {failures.length === 0 && <tr><td className="td text-ink-muted" colSpan={4}>No failures.</td></tr>}
            {failures.map((f) => (
              <tr key={f.id} className="border-t border-line">
                <td className="td font-mono text-xs">{f.code}</td>
                <td className="td"><Link href={`/templates/${encodeURIComponent(f.template_id)}`} className="hover:underline">{f.template_id}</Link></td>
                <td className="td max-w-md text-danger"><span className="line-clamp-2" title={f.error ?? ''}>{f.error ?? '—'}</span></td>
                <td className="td whitespace-nowrap">{dateTime(f.updated_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
