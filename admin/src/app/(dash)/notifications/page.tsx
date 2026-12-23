import Link from 'next/link';
import { Suspense } from 'react';
import { requireAdmin } from '@/lib/auth';
import { dateTime, num } from '@/lib/format';
import { audienceLabel, kindLabel, prizeLabel, type CampaignRow, type CampaignStats } from '@/lib/notifications';
import { templateMediaUrl } from '@/lib/storage';
import { db } from '@/lib/supabase/admin';
import { CampaignActions } from '@/components/CampaignActions';
import { Pager } from '@/components/Pager';
import { SkelTable } from '@/components/Skeleton';
import { keyset, pageOf, readPage } from '@/lib/pagination';

type SP = { cursor?: string; dir?: string; size?: string };

const STATUS: Record<string, string> = {
  scheduled: 'border-gold/40 text-gold',
  sending: 'border-violet/50 text-violet',
  sent: 'border-ok/40 text-ok',
  live: 'border-pink/50 text-pink-soft',
  ended: 'border-line text-ink-muted',
  cancelled: 'border-line text-ink-faint',
  failed: 'border-danger/40 text-danger',
};

const KIND_TONE: Record<string, string> = {
  Push: 'bg-violet/20 text-[#B39DFF]',
  'Scratch card': 'bg-pink/20 text-pink-soft',
  'Update app': 'bg-gold/15 text-gold',
  Notice: 'bg-white/10 text-ink-2',
};

/** What the admin sees: a pop-up that went out is "live" until its end time. */
function shownStatus(c: CampaignRow, now: number) {
  if (c.kind === 'popup' && (c.status === 'sent' || c.status === 'sending')) {
    return c.ends_at && new Date(c.ends_at).getTime() <= now ? 'ended' : 'live';
  }
  return c.status;
}

export default async function NotificationsPage({ searchParams }: { searchParams: Promise<SP> }) {
  await requireAdmin();
  const sp = await searchParams;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Notifications</h1>
          <p className="text-sm text-ink-muted">
            Push notifications and in-app pop-ups (scratch cards, update the app, notices). “Video ready” and “Video failed”
            pushes go out by themselves.
          </p>
        </div>
        <Link href="/notifications/new" className="btn-primary">New notification</Link>
      </div>
      <Suspense key={JSON.stringify(sp)} fallback={<SkelTable rows={8} cols={5} />}>
        <CampaignList sp={sp} />
      </Suspense>
    </div>
  );
}

async function CampaignList({ sp }: { sp: SP }) {
  const page = readPage(sp);
  const { data, error } = await keyset(db().from('campaigns').select('*').neq('status', 'draft'), page);
  if (error) throw new Error(error.message);
  const { rows, newer, older, first } = pageOf(data as CampaignRow[] | null, page);
  const ids = rows.map((r) => r.id);
  const userIds = rows.map((r) => (r.audience.type === 'user' ? r.audience.user_id : null)).filter((x): x is string => Boolean(x));
  const [statsRes, usersRes] = await Promise.all([
    ids.length ? db().rpc('admin_campaign_stats', { p_ids: ids }) : Promise.resolve({ data: [] }),
    userIds.length ? db().from('profiles').select('id,email').in('id', userIds) : Promise.resolve({ data: [] }),
  ]);
  const stats = new Map(((statsRes.data ?? []) as CampaignStats[]).map((s) => [s.campaign_id, s]));
  const emails = new Map(((usersRes.data ?? []) as { id: string; email: string | null }[]).map((u) => [u.id, u.email]));
  const now = Date.now();

  return (
    <div className="space-y-3">
      {rows.length === 0 && first ? (
        <div className="card p-10 text-center">
          <p className="text-lg font-bold">Nothing sent yet</p>
          <p className="mt-1 text-sm text-ink-muted">Send a push, or give users a scratch card that appears when they open the app.</p>
          <Link href="/notifications/new" className="btn-primary mt-4">New notification</Link>
        </div>
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="th">Message</th>
                <th className="th">Who</th>
                <th className="th">When</th>
                <th className="th">Status</th>
                <th className="th text-right">Results</th>
                <th className="th" />
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => {
                const k = kindLabel(c);
                const s = stats.get(c.id);
                const st = shownStatus(c, now);
                const img = templateMediaUrl(c.image_path);
                const pushes = c.kind === 'push' || c.also_push;
                return (
                  <tr key={c.id} className="border-t border-line align-top">
                    <td className="td max-w-[340px]">
                      <div className="flex gap-3">
                        {img ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img src={img} alt="" className="h-12 w-12 shrink-0 rounded-lg border border-line object-cover" />
                        ) : (
                          <div className="h-12 w-12 shrink-0 rounded-lg bg-brand opacity-70" />
                        )}
                        <div className="min-w-0">
                          <span className={`mb-1 inline-block rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${KIND_TONE[k] ?? ''}`}>
                            {k}{c.kind === 'popup' && c.also_push ? ' + push' : ''}
                          </span>
                          <p className="truncate font-semibold text-ink">{c.title}</p>
                          {c.body && <p className="line-clamp-2 text-xs text-ink-muted">{c.body}</p>}
                          {c.reward && <p className="mt-1 text-xs text-gold">{prizeLabel(c.reward)}</p>}
                          {c.update_cfg && (
                            <p className="mt-1 text-xs text-gold">
                              {c.update_cfg.force ? 'Force' : 'Soft'} update · below {c.update_cfg.min_version}
                            </p>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="td text-xs">{audienceLabel(c.audience, c.audience.user_id ? emails.get(c.audience.user_id) : null)}</td>
                    <td className="td whitespace-nowrap text-xs">
                      <p>{dateTime(c.schedule_at ?? c.created_at)}</p>
                      {c.ends_at && <p className="text-ink-faint">until {dateTime(c.ends_at)}</p>}
                    </td>
                    <td className="td">
                      <span className={`pill capitalize ${STATUS[st] ?? ''}`}>{st}</span>
                      {c.error && <p className="mt-1 max-w-[180px] text-[11px] text-danger">{c.error}</p>}
                    </td>
                    <td className="td whitespace-nowrap text-right text-xs tabular-nums">
                      {pushes && (
                        <p>
                          <span className="text-ink">{num(c.sent)}</span> pushed
                          {c.failed > 0 && <span className="text-danger"> · {num(c.failed)} failed</span>}
                        </p>
                      )}
                      {s && pushes && <p className="text-ink-muted">{num(s.opened)} of {num(s.inbox)} opened</p>}
                      {s && c.kind === 'popup' && <p className="text-ink-muted">{num(s.seen)} saw it · {num(s.closed)} closed</p>}
                      {s && c.popup_type === 'scratch' && (
                        <p className="text-gold">{num(s.scratched)} scratched · {num(s.won)} won</p>
                      )}
                    </td>
                    <td className="td">
                      <CampaignActions id={c.id} canCancel={c.status === 'scheduled'} canEnd={st === 'live'} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {(rows.length > 0 || !first) && (
        <Pager path="/notifications" newer={newer} older={older} first={first} size={page.size} shown={rows.length} noun="messages" />
      )}
    </div>
  );
}
