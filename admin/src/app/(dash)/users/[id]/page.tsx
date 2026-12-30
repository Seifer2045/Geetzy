import Link from 'next/link';
import { Suspense } from 'react';
import { notFound } from 'next/navigation';
import { z } from 'zod';
import { db } from '@/lib/supabase/admin';
import { requireAdmin } from '@/lib/auth';
import { ago, dateOnly, dateTime, num } from '@/lib/format';
import { videoCredits } from '@/lib/videoCredits';
import { BlockForm, ClearCreditsForm, DeleteForm, GrantForm } from '@/components/UserActions';
import { SkelCards, SkelTable } from '@/components/Skeleton';
import { SummaryTiles, TabBar, TabContent, TABS, type TabKey } from './sections';

type SP = { tab?: string; v?: string; cursor?: string; dir?: string; size?: string };
type Props = { params: Promise<{ id: string }>; searchParams: Promise<SP> };

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const DATE_KIND: Record<string, string> = { birthday: 'Birthday', anniversary: 'Anniversary', special: 'Special date' };
const LANG: Record<string, string> = { en: 'English', hi: 'हिन्दी (Hindi)' };

type Wallet = { plan_credits: number; plan_expires_at: string | null; bonus_credits: number; free_video: boolean };
type Plan = { kind: string; status: string; start_at: string | null; current_end: string | null; cancel_at_end: boolean; is_test: boolean };
const PLAN_STATUS: Record<string, string> = {
  authenticated: 'Trial', active: 'Active', pending: 'Payment failed, retrying', halted: 'Payment failed, stopped', cancelled: 'Cancelled', completed: 'Finished',
};

function planText(p: Plan): string {
  const end = p.status === 'authenticated' ? p.start_at : p.current_end;
  const running = ['authenticated', 'active'].includes(p.status) && !p.cancel_at_end;
  return [
    p.status === 'active' && p.cancel_at_end ? 'Cancelled' : PLAN_STATUS[p.status] ?? p.status,
    end ? `${running ? 'next payment' : 'until'} ${dateTime(end)}` : '',
    p.is_test ? 'test payment' : '',
  ].filter(Boolean).join(' · ');
}

function myDates(raw: unknown): string {
  if (!raw || typeof raw !== 'object') return '—';
  const out = Object.entries(raw as Record<string, { day?: number; month?: number; year?: number | null }>)
    .filter(([, d]) => d && d.day && d.month)
    .map(([k, d]) => `${DATE_KIND[k] ?? k}: ${d.day} ${MONTHS[(d.month ?? 1) - 1] ?? d.month}${d.year ? ` ${d.year}` : ''}`);
  return out.length ? out.join(' · ') : '—';
}

export default async function UserDetail({ params, searchParams }: Props) {
  const admin = await requireAdmin();
  const { id } = await params;
  const sp = await searchParams;
  if (!z.string().uuid().safeParse(id).success) notFound();
  const tab: TabKey = TABS.some((t) => t.key === sp.tab) ? (sp.tab as TabKey) : 'videos';

  // Profile + sign-in info together (both small, by primary key). Counts and lists stream in below.
  const [perVideo, profile, auth, walletRes, planRes] = await Promise.all([
    videoCredits(),
    db().from('profiles').select('*').eq('id', id).maybeSingle(),
    db().auth.admin.getUserById(id).catch(() => null),
    db().rpc('wallet_summary', { p_user: id }), // null before migration 20261228000000_credits.sql
    db().from('subscriptions').select('kind,status,start_at,current_end,cancel_at_end,is_test').eq('user_id', id)
      .not('status', 'in', '(creating,created,expired)').order('created_at', { ascending: false }).limit(1),
  ]);
  const p = profile.data;
  if (!p) notFound();
  const u = auth?.data?.user ?? null;
  const providers: string[] = (u?.app_metadata?.providers as string[] | undefined) ?? (u?.app_metadata?.provider ? [u.app_metadata.provider] : []);
  const signIn = providers.length ? providers.map((x) => (x === 'google' ? 'Google' : x === 'email' ? 'Email / phone (test)' : x)).join(', ') : '—';

  const wallet = walletRes.data as Wallet | null;
  const credits = wallet ? wallet.plan_credits + wallet.bonus_credits : 0;
  const plan = (planRes.data as Plan[] | null)?.[0];

  const now = Date.now();
  const unlimited = !!p.unlimited_until && new Date(p.unlimited_until).getTime() > now;
  const name: string = p.full_name || p.email || 'No name';

  return (
    <div className="space-y-6">
      {/* ── header */}
      <div className="space-y-3">
        <Link href="/users" className="text-sm text-ink-muted hover:text-ink">← Users</Link>
        <div className="flex flex-wrap items-center gap-4">
          <div className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-brand text-xl font-extrabold text-white">
            {name.trim().charAt(0).toUpperCase() || '?'}
          </div>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-2xl font-extrabold tracking-tight">{name}</h1>
            <p className="truncate text-sm text-ink-muted">{[p.email, p.phone].filter(Boolean).join(' · ') || '—'}</p>
            <p className="font-mono text-[11px] text-ink-faint">{p.id}</p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {p.blocked_at ? <span className="pill border-danger/40 text-danger">Blocked</span> : <span className="pill text-ok">Active</span>}
            {unlimited && <span className="pill text-gold">Unlimited</span>}
            {credits > 0 && <span className="pill text-gold">{num(credits)} credits</span>}
            {p.onboarded_at === null && <span className="pill text-ink-faint">Not onboarded</span>}
            {p.app_language && <span className="pill">{LANG[p.app_language] ?? p.app_language}</span>}
          </div>
        </div>
      </div>

      {/* ── numbers (one database call) */}
      <Suspense fallback={<SkelCards n={12} className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6" />}>
        <SummaryTiles id={id} />
      </Suspense>

      {/* ── every profile field + actions */}
      <div className="grid gap-4 lg:grid-cols-3">
        <section className="card space-y-3 p-4 lg:col-span-2">
          <h2 className="text-sm font-semibold text-ink-2">Profile</h2>
          <dl className="grid grid-cols-1 gap-x-6 gap-y-3 text-sm sm:grid-cols-2 xl:grid-cols-3">
            <Row k="Full name" v={p.full_name} />
            <Row k="Email" v={p.email} />
            <Row k="Phone" v={p.phone ?? u?.phone ?? null} />
            <Row k="Date of birth" v={p.birth_date ? dateOnly(p.birth_date) : null} />
            <Row k="Saved dates (For me)" v={myDates(p.my_dates)} />
            <Row k="App language" v={LANG[p.app_language] ?? p.app_language} />
            <Row k="Signs in with" v={signIn} />
            <Row k="Last sign-in" v={u?.last_sign_in_at ? `${dateTime(u.last_sign_in_at)} (${ago(u.last_sign_in_at)})` : null} />
            <Row k="Joined" v={`${dateTime(p.created_at)} (${ago(p.created_at)})`} />
            <Row k="Onboarded" v={p.onboarded_at ? dateTime(p.onboarded_at) : p.onboarded_at === null ? 'Not yet' : null} />
            <Row k="18+ confirmed" v={p.age_confirmed_at ? dateTime(p.age_confirmed_at) : 'Not yet'} />
            <Row k="Push notifications" v={p.push_enabled === false ? 'Turned off' : 'On'} />
            <Row k="Credits" v={wallet ? `${num(credits)} (${num(wallet.plan_credits)} from the plan, ${num(wallet.bonus_credits)} that never end)` : null} />
            <Row k="Plan credits end" v={wallet?.plan_credits && wallet.plan_expires_at ? dateTime(wallet.plan_expires_at) : null} />
            <Row k="Free first video" v={wallet ? (wallet.free_video ? 'Not used yet' : 'Used') : null} />
            <Row k="Plan" v={plan ? planText(plan) : 'None'} />
            <Row k="Unlimited until" v={p.unlimited_until ? `${dateTime(p.unlimited_until)}${unlimited ? '' : ' (ended)'}` : null} />
            <Row k="Blocked" v={p.blocked_at ? dateTime(p.blocked_at) : 'No'} />
            <Row k="Profile changed" v={dateTime(p.updated_at)} />
            <Row k="Email confirmed" v={u?.email_confirmed_at ? dateTime(u.email_confirmed_at) : null} />
          </dl>
          <div className="flex flex-wrap gap-2 border-t border-line pt-3">
            <BlockForm userId={p.id} blocked={!!p.blocked_at} />
            {admin.role === 'super' && (credits > 0 || unlimited) && <ClearCreditsForm userId={p.id} />}
          </div>
        </section>
        <GrantForm userId={p.id} perVideo={perVideo} />
      </div>

      {/* ── lists, one tab at a time, each paged */}
      <div className="space-y-4">
        <TabBar id={id} tab={tab} />
        <Suspense key={JSON.stringify(sp)} fallback={<SkelTable rows={8} cols={6} />}>
          <TabContent id={id} tab={tab} sp={sp} />
        </Suspense>
      </div>

      {admin.role === 'super' && <DeleteForm userId={p.id} email={p.email ?? ''} />}
    </div>
  );
}

function Row({ k, v }: { k: string; v: string | null | undefined }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] uppercase tracking-wider text-ink-faint">{k}</dt>
      <dd className="break-words text-ink">{v || '—'}</dd>
    </div>
  );
}
