import Link from 'next/link';
import { db } from '@/lib/supabase/admin';
import { GIFT_STATUS, PAY_PROVIDER, ago, dateTime, inr, num, usd } from '@/lib/format';
import { keyset, pageOf, readPage } from '@/lib/pagination';
import { Pager } from '@/components/Pager';

// ─────────────────────────────────────────────────────────── summary (one RPC)
type Summary = {
  videos: { total: number; active: number; deleted: number; for_self: number; templates: number; first_at: string | null; last_at: string | null };
  by_status: Record<string, number>;
  payments: Record<string, { count: number; amount: number }>;
  song_drafts: number | null;
  ai: { calls: number; errors: number; cost_usd: number } | null;
  devices: { active: number; total: number; last_seen_at: string | null } | null;
  app_version: string | null;
  notifications: { total: number; unread: number } | null;
  rewards: { total: number; open: number; used: number } | null;
  grants: number | null;
};

const IN_PROGRESS = ['queued', 'writing_lyrics', 'composing', 'rendering'];

/** Before migration 20261224000000_admin_speed.sql: the same numbers from plain reads (capped, slower). */
async function fallbackSummary(id: string): Promise<Summary> {
  const [g, p] = await Promise.all([
    db().from('gifts').select('status,deleted_at,for_self,template_id,created_at').eq('user_id', id).limit(5000),
    db().from('payments').select('provider,amount_inr').eq('user_id', id).eq('status', 'verified').limit(5000),
  ]);
  const gifts = g.data ?? [];
  const by_status: Record<string, number> = {};
  for (const x of gifts) by_status[x.status] = (by_status[x.status] ?? 0) + 1;
  const payments: Summary['payments'] = {};
  for (const x of p.data ?? []) {
    const cur = payments[x.provider] ?? { count: 0, amount: 0 };
    payments[x.provider] = { count: cur.count + 1, amount: cur.amount + (x.amount_inr ?? 0) };
  }
  const times = gifts.map((x) => x.created_at).sort();
  return {
    videos: {
      total: gifts.length, active: gifts.filter((x) => !x.deleted_at).length, deleted: gifts.filter((x) => x.deleted_at).length,
      for_self: gifts.filter((x) => x.for_self).length, templates: new Set(gifts.map((x) => x.template_id)).size,
      first_at: times[0] ?? null, last_at: times[times.length - 1] ?? null,
    },
    by_status, payments, song_drafts: null, ai: null, devices: null, app_version: null, notifications: null, rewards: null, grants: null,
  };
}

function Tile({ label, value, hint, tone = '' }: { label: string; value: string; hint?: string; tone?: string }) {
  return (
    <div className="card p-4">
      <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">{label}</p>
      <p className={`mt-1 text-2xl font-extrabold tabular-nums tracking-tight ${tone}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-ink-faint">{hint}</p>}
    </div>
  );
}

export async function SummaryTiles({ id }: { id: string }) {
  const res = await db().rpc('admin_user_summary', { p_user_id: id });
  const s: Summary = res.error || !res.data ? await fallbackSummary(id) : (res.data as Summary);
  const st = (k: string) => s.by_status[k] ?? 0;
  const pay = (k: string) => s.payments[k] ?? { count: 0, amount: 0 };
  const inProgress = IN_PROGRESS.reduce((n, k) => n + st(k), 0);
  const freeUnlocks = pay('credit').count + pay('free').count + pay('voucher').count;
  const dash = '—';

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Tile label="Videos made" value={num(s.videos.total)} tone="text-ink"
          hint={`${num(s.videos.active)} in library · ${num(s.videos.deleted)} deleted`} />
        <Tile label="Paid / HD" value={num(st('paid'))} tone="text-ok" hint={`${num(pay('google_play').count)} bought on Google Play`} />
        <Tile label="Preview waiting" value={num(st('preview_ready'))} hint="made, not unlocked yet" />
        <Tile label="Failed" value={num(st('failed'))} tone={st('failed') ? 'text-danger' : ''} hint={inProgress ? `${num(inProgress)} in progress now` : 'none in progress'} />
        <Tile label="Money paid" value={inr(pay('google_play').amount)} tone="text-gold"
          hint={pay('fake').count ? `+ ${inr(pay('fake').amount)} test payments (${num(pay('fake').count)})` : 'Google Play only'} />
        <Tile label="Free unlocks" value={num(freeUnlocks)}
          hint={`${num(pay('credit').count)} credit · ${num(pay('free').count)} free · ${num(pay('voucher').count)} voucher`} />
        <Tile label="Templates used" value={num(s.videos.templates)} hint={s.videos.last_at ? `last video ${ago(s.videos.last_at)}` : 'no video yet'} />
        <Tile label="For themselves" value={num(s.videos.for_self)} hint={`${num(s.videos.total - s.videos.for_self)} for someone else`} />
        <Tile label="AI songs drafted" value={s.song_drafts == null ? dash : num(s.song_drafts)} hint="on the song screen" />
        <Tile label="AI cost (est.)" value={s.ai ? usd(s.ai.cost_usd) : dash} hint={s.ai ? `${num(s.ai.calls)} calls · ${num(s.ai.errors)} failed` : undefined} />
        <Tile label="Phones" value={s.devices ? num(s.devices.active) : dash}
          hint={s.devices ? `seen ${ago(s.devices.last_seen_at)}${s.app_version ? ` · app ${s.app_version}` : ''}` : undefined} />
        <Tile label="Rewards open" value={s.rewards ? num(s.rewards.open) : dash}
          hint={s.rewards ? `${num(s.rewards.used)} used of ${num(s.rewards.total)}${s.notifications ? ` · ${num(s.notifications.unread)} unread notes` : ''}` : undefined} />
      </div>
      {res.error && (
        <p className="text-xs text-gold">Some numbers need the migration 20261224000000_admin_speed.sql (run it in the Supabase SQL editor).</p>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────── tabs
export const TABS = [
  { key: 'videos', label: 'Videos' },
  { key: 'credits', label: 'Credits' },
  { key: 'plan', label: 'Plan payments' },
  { key: 'payments', label: 'Video payments' },
  { key: 'grants', label: 'Given by admin' },
  { key: 'rewards', label: 'Rewards' },
  { key: 'phones', label: 'Phones' },
] as const;
export type TabKey = (typeof TABS)[number]['key'];

export function TabBar({ id, tab }: { id: string; tab: TabKey }) {
  return (
    <nav className="flex gap-1 overflow-x-auto border-b border-line" aria-label="User details">
      {TABS.map((t) => (
        <Link
          key={t.key} href={`/users/${id}?tab=${t.key}`} scroll={false} aria-current={t.key === tab ? 'page' : undefined}
          className={`-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-semibold transition ${
            t.key === tab ? 'border-violet text-ink' : 'border-transparent text-ink-muted hover:text-ink'}`}
        >
          {t.label}
        </Link>
      ))}
    </nav>
  );
}

type SP = { tab?: string; v?: string; cursor?: string; dir?: string; size?: string };

function Table({ head, empty, children, minW = 'min-w-[720px]' }: { head: string[]; empty: string; children: React.ReactNode[]; minW?: string }) {
  return (
    <div className="card overflow-x-auto">
      <table className={`w-full ${minW}`}>
        <thead><tr>{head.map((h, i) => <th key={i} className="th">{h}</th>)}</tr></thead>
        <tbody>
          {children.length === 0 ? <tr><td className="td text-ink-muted" colSpan={head.length}>{empty}</td></tr> : children}
        </tbody>
      </table>
    </div>
  );
}

const LATEST = 100;
const LEDGER_KIND: Record<string, string> = {
  trial: 'Trial started', monthly: 'Monthly credits', admin: 'Given by admin', scratch: 'Scratch card prize', video: 'Video made',
  free_video: 'Free first video', returned: 'Returned (video failed)', expired: 'Plan ended', cleared: 'Cleared by admin',
};
const NeedsCredits = () => <p className="text-xs text-gold">This needs the migration 20261228000000_credits.sql.</p>;

const V_FILTERS = [
  { key: '', label: 'All' },
  { key: 'paid', label: 'Paid / HD' },
  { key: 'preview_ready', label: 'Preview waiting' },
  { key: 'progress', label: 'In progress' },
  { key: 'failed', label: 'Failed' },
  { key: 'deleted', label: 'Deleted' },
];

export async function TabContent({ id, tab, sp }: { id: string; tab: TabKey; sp: SP }) {
  const page = readPage(sp);
  const path = `/users/${id}`;

  if (tab === 'videos') {
    const v = V_FILTERS.some((f) => f.key === sp.v) ? sp.v ?? '' : '';
    let q = db().from('gifts')
      .select('id,code,template_id,status,price_inr,error,created_at,deleted_at,recipient_name,sender_name,for_self,templates(name)')
      .eq('user_id', id);
    if (v === 'deleted') q = q.not('deleted_at', 'is', null);
    else if (v === 'progress') q = q.in('status', IN_PROGRESS);
    else if (v) q = q.eq('status', v);
    const { data, error } = await keyset(q, page);
    if (error) throw new Error(error.message);
    type Row = { id: string; code: string; template_id: string; status: string; price_inr: number; error: string | null; created_at: string;
      deleted_at: string | null; recipient_name: string; sender_name: string; for_self: boolean; templates: { name: string } | null };
    const r = pageOf(data as unknown as Row[], page);
    return (
      <div className="space-y-3">
        <div className="flex flex-wrap gap-1.5">
          {V_FILTERS.map((f) => (
            <Link key={f.key || 'all'} href={`${path}?tab=videos${f.key ? `&v=${f.key}` : ''}`} scroll={false}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${v === f.key ? 'bg-brand text-white' : 'border border-line text-ink-2 hover:bg-white/5'}`}>
              {f.label}
            </Link>
          ))}
        </div>
        <Table head={['Code', 'Template', 'For', 'Status', 'Price', 'Made', 'Error']} empty="No videos here." minW="min-w-[900px]">
          {r.rows.map((g) => {
            const s = GIFT_STATUS[g.status] ?? { label: g.status, tone: '' };
            return (
              <tr key={g.id} className={`border-t border-line align-top ${g.deleted_at ? 'opacity-60' : ''}`}>
                <td className="td whitespace-nowrap font-mono text-xs">
                  {g.code}
                  {g.deleted_at && <span className="mt-0.5 block font-sans text-[11px] text-ink-faint">deleted {dateTime(g.deleted_at)}</span>}
                </td>
                <td className="td">
                  <Link href={`/templates/${encodeURIComponent(g.template_id)}`} className="text-ink hover:underline">{g.templates?.name ?? g.template_id}</Link>
                  <span className="block font-mono text-[11px] text-ink-faint">{g.template_id}</span>
                </td>
                <td className="td">
                  {g.for_self ? <span className="text-ink">For themselves</span> : <span className="text-ink">{g.recipient_name}</span>}
                  {!g.for_self && g.sender_name && <span className="block text-[11px] text-ink-faint">from {g.sender_name}</span>}
                </td>
                <td className="td"><span className={`pill whitespace-nowrap ${s.tone}`}>{s.label}</span></td>
                <td className="td whitespace-nowrap">{g.price_inr === 0 ? 'Free' : inr(g.price_inr)}</td>
                <td className="td whitespace-nowrap">{dateTime(g.created_at)}</td>
                <td className="td max-w-xs text-xs text-danger"><span className="line-clamp-2" title={g.error ?? ''}>{g.error ?? ''}</span></td>
              </tr>
            );
          })}
        </Table>
        <Pager path={path} params={{ tab, v: v || undefined }} {...r} size={page.size} shown={r.rows.length} noun="videos" />
      </div>
    );
  }

  if (tab === 'credits') {
    const { data, error } = await db().from('credit_ledger').select('id,kind,delta,note,created_at,gifts(code)').eq('user_id', id)
      .order('id', { ascending: false }).limit(LATEST);
    if (error) return <NeedsCredits />;
    type Row = { id: number; kind: string; delta: number; note: string | null; created_at: string; gifts: { code: string } | null };
    const rows = data as unknown as Row[];
    return (
      <div className="space-y-3">
        <Table head={['When', 'What', 'Credits', 'Video', 'Note']} empty="No credits used or given yet.">
          {rows.map((x) => (
            <tr key={x.id} className="border-t border-line">
              <td className="td whitespace-nowrap">{dateTime(x.created_at)}</td>
              <td className="td">{LEDGER_KIND[x.kind] ?? x.kind}</td>
              <td className={`td tabular-nums ${x.delta > 0 ? 'text-ok' : ''}`}>{x.delta > 0 ? `+${x.delta}` : x.delta === 0 ? 'Free' : x.delta}</td>
              <td className="td font-mono text-xs">{x.gifts?.code ?? '—'}</td>
              <td className="td">{x.note ?? ''}</td>
            </tr>
          ))}
        </Table>
        {rows.length === LATEST && <p className="text-xs text-ink-faint">Showing the latest {LATEST}.</p>}
      </div>
    );
  }

  if (tab === 'plan') {
    const { data, error } = await db().from('billing_payments').select('id,razorpay_payment_id,kind,amount_inr,credits,method,is_test,created_at')
      .eq('user_id', id).order('created_at', { ascending: false }).limit(LATEST);
    if (error) return <NeedsCredits />;
    return (
      <Table head={['When', 'What', 'Amount', 'Credits', 'Paid with', 'Razorpay payment']} empty="No plan payments.">
        {data.map((x) => (
          <tr key={x.id} className="border-t border-line">
            <td className="td whitespace-nowrap">{dateTime(x.created_at)}</td>
            <td className="td">{x.kind === 'trial' ? 'Trial' : 'Monthly plan'}</td>
            <td className="td whitespace-nowrap tabular-nums">{inr(x.amount_inr)}{x.is_test && <span className="pill ml-2 text-gold">Test</span>}</td>
            <td className="td tabular-nums">{num(x.credits)}</td>
            <td className="td uppercase">{x.method ?? '—'}</td>
            <td className="td font-mono text-[11px] text-ink-faint">{x.razorpay_payment_id}</td>
          </tr>
        ))}
      </Table>
    );
  }

  if (tab === 'payments') {
    const { data, error } = await keyset(
      db().from('payments').select('id,gift_id,provider,product_id,order_id,amount_inr,status,verified_at,created_at,gifts(code)').eq('user_id', id),
      page,
    );
    if (error) throw new Error(error.message);
    type Row = { id: string; provider: string; product_id: string | null; order_id: string | null; amount_inr: number; status: string;
      verified_at: string | null; created_at: string; gifts: { code: string } | null };
    const r = pageOf(data as unknown as Row[], page);
    return (
      <div className="space-y-3">
        <Table head={['When', 'Video', 'How', 'Amount', 'Status', 'Order']} empty="No payments.">
          {r.rows.map((x) => (
            <tr key={x.id} className="border-t border-line">
              <td className="td whitespace-nowrap">{dateTime(x.created_at)}</td>
              <td className="td font-mono text-xs">{x.gifts?.code ?? '—'}</td>
              <td className="td">
                <span className={x.provider === 'google_play' ? 'text-ink' : x.provider === 'fake' ? 'text-gold' : 'text-ink-2'}>{PAY_PROVIDER[x.provider] ?? x.provider}</span>
                {x.product_id && <span className="block font-mono text-[11px] text-ink-faint">{x.product_id}</span>}
              </td>
              <td className="td whitespace-nowrap tabular-nums">{inr(x.amount_inr)}</td>
              <td className="td">{x.status}</td>
              <td className="td font-mono text-[11px] text-ink-faint">{x.order_id ?? '—'}</td>
            </tr>
          ))}
        </Table>
        <Pager path={path} params={{ tab }} {...r} size={page.size} shown={r.rows.length} noun="payments" />
      </div>
    );
  }

  if (tab === 'grants') {
    const { data, error } = await keyset(
      db().from('credit_grants').select('id,kind,amount,expires_at,note,created_at,admin_id').eq('user_id', id),
      page,
    );
    if (error) throw new Error(error.message);
    type Row = { id: string; kind: string; amount: number; expires_at: string | null; note: string | null; created_at: string; admin_id: string | null };
    const r = pageOf(data as Row[], page);
    const adminIds = [...new Set(r.rows.map((g) => g.admin_id).filter(Boolean))] as string[];
    const emails = new Map<string, string>();
    if (adminIds.length) {
      const { data: ps } = await db().from('profiles').select('id,email').in('id', adminIds);
      ps?.forEach((x) => emails.set(x.id, x.email ?? x.id));
    }
    return (
      <div className="space-y-3">
        <Table head={['When', 'Type', 'Amount', 'Expires', 'By', 'Note']} empty="Nothing given by an admin.">
          {r.rows.map((g) => (
            <tr key={g.id} className="border-t border-line">
              <td className="td whitespace-nowrap">{dateTime(g.created_at)}</td>
              <td className="td">{g.kind === 'credits' ? 'Credits' : 'Unlimited'}</td>
              <td className="td tabular-nums">{g.amount}{g.kind === 'unlimited' ? ' days' : ''}</td>
              <td className="td whitespace-nowrap">{dateTime(g.expires_at)}</td>
              <td className="td text-xs">{(g.admin_id && emails.get(g.admin_id)) || '—'}</td>
              <td className="td">{g.note ?? ''}</td>
            </tr>
          ))}
        </Table>
        <p className="text-xs text-ink-faint">Rows from before the credit system (December 2026) count free videos, not credits.</p>
        <Pager path={path} params={{ tab }} {...r} size={page.size} shown={r.rows.length} noun="grants" />
      </div>
    );
  }

  if (tab === 'rewards') {
    const { data, error } = await keyset(
      db().from('user_rewards').select('id,percent_off,amount_off,expires_at,used_at,created_at,campaigns(title),gifts(code)').eq('user_id', id),
      page,
    );
    if (error) throw new Error(error.message);
    type Row = { id: string; percent_off: number | null; amount_off: number | null; expires_at: string; used_at: string | null; created_at: string;
      campaigns: { title: string } | null; gifts: { code: string } | null };
    const r = pageOf(data as unknown as Row[], page);
    const now = Date.now();
    return (
      <div className="space-y-3">
        <Table head={['Won', 'Prize', 'From', 'Expires', 'Status']} empty="No scratch-card rewards.">
          {r.rows.map((x) => {
            const used = !!x.used_at, expired = !used && new Date(x.expires_at).getTime() <= now;
            return (
              <tr key={x.id} className="border-t border-line">
                <td className="td whitespace-nowrap">{dateTime(x.created_at)}</td>
                <td className="td text-gold">{x.percent_off ? `${x.percent_off}% off` : `₹${x.amount_off} off`}</td>
                <td className="td">{x.campaigns?.title ?? '—'}</td>
                <td className="td whitespace-nowrap">{dateTime(x.expires_at)}</td>
                <td className="td">
                  {used ? <span className="pill text-ok">Used{x.gifts?.code ? ` on ${x.gifts.code}` : ''}</span>
                    : expired ? <span className="pill text-ink-faint">Expired</span> : <span className="pill text-gold">Open</span>}
                </td>
              </tr>
            );
          })}
        </Table>
        <Pager path={path} params={{ tab }} {...r} size={page.size} shown={r.rows.length} noun="rewards" />
      </div>
    );
  }

  // phones: few rows per user, no paging needed
  const { data, error } = await db().from('devices')
    .select('id,platform,app_version,created_at,last_seen_at,disabled_at').eq('user_id', id)
    .order('last_seen_at', { ascending: false }).limit(50);
  if (error) throw new Error(error.message);
  return (
    <Table head={['Phone', 'App version', 'Push', 'First seen', 'Last seen']} empty="No phone has registered for notifications yet." minW="min-w-[600px]">
      {(data ?? []).map((d) => (
        <tr key={d.id} className="border-t border-line">
          <td className="td capitalize">{d.platform}</td>
          <td className="td font-mono text-xs">{d.app_version ?? '—'}</td>
          <td className="td">{d.disabled_at ? <span className="pill text-ink-faint">Off (token dead)</span> : <span className="pill text-ok">On</span>}</td>
          <td className="td whitespace-nowrap">{dateTime(d.created_at)}</td>
          <td className="td whitespace-nowrap">{dateTime(d.last_seen_at)} <span className="text-xs text-ink-faint">({ago(d.last_seen_at)})</span></td>
        </tr>
      ))}
    </Table>
  );
}
