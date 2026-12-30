import Link from 'next/link';
import { Suspense } from 'react';
import { db } from '@/lib/supabase/admin';
import { requireAdmin } from '@/lib/auth';
import { dateTime, num } from '@/lib/format';
import { keyset, pageOf, readPage, safeSearch } from '@/lib/pagination';
import { Pager } from '@/components/Pager';
import { SkelTable } from '@/components/Skeleton';

type SP = { q?: string; filter?: string; cursor?: string; dir?: string; size?: string };
type Props = { searchParams: Promise<SP> };

type UserRow = {
  id: string; email: string | null; full_name: string | null; phone: string | null; created_at: string;
  unlimited_until: string | null; blocked_at: string | null;
};

export default async function UsersPage({ searchParams }: Props) {
  await requireAdmin();
  const sp = await searchParams;
  const q = safeSearch(sp.q);
  const filter = sp.filter === 'credits' || sp.filter === 'blocked' ? sp.filter : '';

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-extrabold tracking-tight">Users</h1>

      <form className="flex flex-wrap gap-2" action="/users">
        <input name="q" defaultValue={q} placeholder="Search email, name or phone" className="input max-w-sm" />
        <select name="filter" defaultValue={filter} className="input w-auto">
          <option value="">All users</option>
          <option value="credits">Has free credits</option>
          <option value="blocked">Blocked</option>
        </select>
        {sp.size && <input type="hidden" name="size" value={sp.size} />}
        <button className="btn-primary">Search</button>
        {(q || filter || sp.cursor) && <Link href="/users" className="btn-glass">Reset</Link>}
      </form>

      {/* The search bar shows at once; the table streams in when its query is done. */}
      <Suspense key={JSON.stringify(sp)} fallback={<SkelTable rows={10} cols={6} />}>
        <UsersTable sp={sp} q={q} filter={filter} />
      </Suspense>
    </div>
  );
}

async function UsersTable({ sp, q, filter }: { sp: SP; q: string; filter: string }) {
  const page = readPage(sp);
  const now = new Date();

  // "estimated" = an exact count for small results and Postgres' own estimate for very big ones (never a slow full count).
  let query = db()
    .from('profiles')
    .select(
      // The empty embed is only there to filter on the wallet; it adds no data.
      `id,email,full_name,phone,created_at,unlimited_until,blocked_at${filter === 'credits' ? ',credit_wallets()' : ''}` as 'id,email,full_name,phone,created_at,unlimited_until,blocked_at',
      { count: 'estimated' },
    );
  if (q) query = query.or(`email.ilike.%${q}%,full_name.ilike.%${q}%,phone.ilike.%${q}%`);
  if (filter === 'credits') {
    query = query
      .or('plan_credits.gt.0,bonus_credits.gt.0', { referencedTable: 'credit_wallets' })
      .or(`credit_wallets.not.is.null,unlimited_until.gt.${now.toISOString()}`);
  }
  if (filter === 'blocked') query = query.not('blocked_at', 'is', null);

  const { data, error, count } = await keyset(query, page);
  if (error) throw new Error(error.message);
  const { rows, newer, older, first } = pageOf(data as UserRow[] | null, page);

  // Videos per user for THIS page only: one grouped query on the gifts (user_id) index.
  const counts = new Map<string, { videos: number; paid: number }>();
  let countsOk = true;
  if (rows.length) {
    const res = await db().rpc('admin_user_video_counts', { p_ids: rows.map((r) => r.id) });
    if (res.error) countsOk = false; // migration 20261224000000_admin_speed.sql not applied yet
    for (const c of (res.data ?? []) as { user_id: string; videos: number; paid: number }[]) counts.set(c.user_id, c);
  }

  const credits = new Map<string, number>();
  if (rows.length) {
    // Empty before migration 20261228000000_credits.sql.
    const { data: wallets } = await db().from('credit_wallets').select('user_id,plan_credits,plan_expires_at,bonus_credits').in('user_id', rows.map((r) => r.id));
    for (const w of wallets ?? []) {
      const planLive = !w.plan_expires_at || new Date(w.plan_expires_at).getTime() > now.getTime();
      credits.set(w.user_id, w.bonus_credits + (planLive ? w.plan_credits : 0));
    }
  }

  return (
    <div className="space-y-3">
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[760px]">
          <thead>
            <tr>
              <th className="th">User</th><th className="th">Phone</th><th className="th">Joined</th>
              <th className="th text-right">Videos</th><th className="th">Credits</th><th className="th">Status</th><th className="th" />
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && <tr><td className="td" colSpan={7}>No users found.</td></tr>}
            {rows.map((u) => {
              const unlimited = u.unlimited_until && new Date(u.unlimited_until).getTime() > now.getTime();
              const c = counts.get(u.id);
              return (
                <tr key={u.id} className="group border-t border-line hover:bg-white/[0.03]">
                  <td className="td">
                    <Link href={`/users/${u.id}`} className="font-semibold text-ink hover:underline">{u.full_name || u.email || 'No name'}</Link>
                    <div className="text-xs text-ink-muted">{u.email ?? '—'}</div>
                  </td>
                  <td className="td whitespace-nowrap">{u.phone ?? '—'}</td>
                  <td className="td whitespace-nowrap">{dateTime(u.created_at)}</td>
                  <td className="td text-right tabular-nums">
                    {!countsOk ? '—' : (
                      <>
                        <span className="font-semibold text-ink">{num(c?.videos ?? 0)}</span>
                        {c?.paid ? <span className="block text-[11px] text-ok">{num(c.paid)} paid</span> : null}
                      </>
                    )}
                  </td>
                  <td className="td">
                    {unlimited ? <span className="pill text-gold">Unlimited</span> : credits.get(u.id) ? num(credits.get(u.id)) : '—'}
                  </td>
                  <td className="td">
                    {u.blocked_at ? <span className="pill border-danger/40 text-danger">Blocked</span> : <span className="pill text-ok">Active</span>}
                  </td>
                  <td className="td text-right">
                    <Link href={`/users/${u.id}`} className="btn-glass px-3 py-1 text-xs">Open</Link>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Pager
        path="/users" params={{ q: q || undefined, filter: filter || undefined }}
        newer={newer} older={older} first={first} size={page.size} shown={rows.length} total={count} noun="users"
      />
      {!countsOk && <p className="text-xs text-gold">Video counts need the migration 20261224000000_admin_speed.sql.</p>}
    </div>
  );
}
