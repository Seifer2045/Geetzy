import { Suspense } from 'react';
import { db } from '@/lib/supabase/admin';
import { requireAdmin } from '@/lib/auth';
import { dateTime } from '@/lib/format';
import { pageSize } from '@/lib/pagination';
import { Pager } from '@/components/Pager';
import { SkelTable } from '@/components/Skeleton';

type SP = { cursor?: string; dir?: string; size?: string };
type Props = { searchParams: Promise<SP> };

export default async function AuditPage({ searchParams }: Props) {
  await requireAdmin();
  const sp = await searchParams;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-extrabold tracking-tight">Audit log</h1>
      <Suspense key={JSON.stringify(sp)} fallback={<SkelTable rows={10} cols={5} />}>
        <AuditTable sp={sp} />
      </Suspense>
    </div>
  );
}

// The log's id only grows, so the id alone is the page cursor (one primary-key read per page).
async function AuditTable({ sp }: { sp: SP }) {
  const size = pageSize(sp.size);
  const at = /^\d{1,18}$/.test(sp.cursor ?? '') ? Number(sp.cursor) : null;
  const newer = at !== null && sp.dir === 'newer';

  let q = db().from('admin_audit_log').select('id,admin_id,action,target_type,target_id,meta,created_at', { count: 'estimated' })
    .order('id', { ascending: newer }).limit(size + 1);
  if (at !== null) q = newer ? q.gt('id', at) : q.lt('id', at);
  const { data, error, count } = await q;
  if (error) throw new Error(error.message);

  const all = data ?? [];
  const more = all.length > size;
  const page = all.slice(0, size);
  if (newer) page.reverse();
  const top = page[0] ? String(page[0].id) : null;
  const bottom = page.length ? String(page[page.length - 1].id) : null;
  const links = newer
    ? { newer: more ? top : null, older: bottom, first: !more }
    : { newer: at !== null ? top : null, older: more ? bottom : null, first: at === null };

  // resolve admin emails with one query
  const ids = [...new Set(page.map((r) => r.admin_id).filter(Boolean))] as string[];
  const emails = new Map<string, string>();
  if (ids.length) {
    const { data: ps } = await db().from('profiles').select('id,email').in('id', ids);
    ps?.forEach((p) => emails.set(p.id, p.email ?? p.id));
  }

  return (
    <div className="space-y-3">
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[760px]">
          <thead><tr><th className="th">When</th><th className="th">Admin</th><th className="th">Action</th><th className="th">Target</th><th className="th">Details</th></tr></thead>
          <tbody>
            {page.length === 0 && <tr><td className="td text-ink-muted" colSpan={5}>Nothing yet.</td></tr>}
            {page.map((r) => (
              <tr key={r.id} className="border-t border-line align-top">
                <td className="td whitespace-nowrap">{dateTime(r.created_at)}</td>
                <td className="td">{(r.admin_id && emails.get(r.admin_id)) || '—'}</td>
                <td className="td font-mono text-xs">{r.action}</td>
                <td className="td text-xs">{r.target_type ? `${r.target_type}:${r.target_id}` : '—'}</td>
                <td className="td max-w-sm break-all font-mono text-[11px] text-ink-muted">
                  {Object.keys(r.meta ?? {}).length ? JSON.stringify(r.meta) : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager path="/audit" {...links} size={size} shown={page.length} total={count} noun="entries" />
    </div>
  );
}
