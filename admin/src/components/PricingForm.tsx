'use client';

import { useMemo, useState, useTransition, type ReactNode } from 'react';
import { useRouter } from 'next/navigation';
import { publishOfferAction } from '@/app/(dash)/pricing/actions';
import { Field } from '@/components/formKit';
import {
  fillText, NUMBERS, offerChanges, offerProblems, TEXT_MAX, videosFor, type Lang, type NumberKey, type Offer, type OfferRow, type PlanTexts,
} from '@/lib/offers';
import { dateTime } from '@/lib/format';

type PlanKey = 'trial' | 'monthly';

const pick = (o: Offer): Offer => ({
  trial_enabled: o.trial_enabled, trial_inr: o.trial_inr, trial_credits: o.trial_credits, trial_days: o.trial_days,
  monthly_inr: o.monthly_inr, monthly_credits: o.monthly_credits, video_credits: o.video_credits, texts: o.texts,
});

function Switch<T extends string>({ value, options, onChange, label }: { value: T; options: [T, string][]; onChange: (v: T) => void; label: string }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-xl border border-line bg-white/[0.04] p-1">
      {options.map(([v, text]) => (
        <button
          key={v} type="button" role="radio" aria-checked={v === value} onClick={() => onChange(v)}
          className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${v === value ? 'bg-violet/40 text-ink' : 'text-ink-muted hover:text-ink'}`}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

const Panel = ({ title, hint, right, children }: { title: string; hint: string; right?: ReactNode; children: ReactNode }) => (
  <section className="card space-y-4 p-5">
    <div className="flex items-start justify-between gap-3">
      <div>
        <h2 className="text-base font-bold">{title}</h2>
        <p className="text-sm text-ink-muted">{hint}</p>
      </div>
      {right}
    </div>
    {children}
  </section>
);

/** Prices, credits and paywall texts with a live phone preview. Nothing changes in the app until Publish is confirmed. */
export function PricingForm({ rows, subscribers, covers }: { rows: OfferRow[]; subscribers: number; covers: string[] }) {
  const live = rows[0];
  const router = useRouter();
  const [o, setO] = useState<Offer>(() => pick(live));
  const [lang, setLang] = useState<Lang>('en');
  const [plan, setPlan] = useState<PlanKey>(live.trial_enabled ? 'trial' : 'monthly');
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState('');
  const [busy, start] = useTransition();

  const problems = useMemo(() => offerProblems(o), [o]);
  const changes = useMemo(() => offerChanges(live, o), [live, o]);
  const set = (patch: Partial<Offer>) => {
    setConfirming(false);
    setError('');
    setO((old) => ({ ...old, ...patch }));
  };
  const setText = (key: keyof PlanTexts, value: string) =>
    set({ texts: { ...o.texts, [lang]: { ...o.texts[lang], [plan]: { ...o.texts[lang][plan], [key]: value } } } });
  const setBenefit = (n: number, value: string) =>
    set({ texts: { ...o.texts, [lang]: { ...o.texts[lang], benefits: o.texts[lang].benefits.map((b, i) => (i === n ? value : b)) } } });

  const num = (key: NumberKey, label: string, hint: string) => (
    <Field label={label} hint={hint}>
      <span className="relative block">
        {NUMBERS[key].unit && <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-gold">{NUMBERS[key].unit}</span>}
        <input
          type="number" inputMode="numeric" min={1} max={NUMBERS[key].max} step={1} aria-label={NUMBERS[key].label}
          className={`input tabular-nums ${NUMBERS[key].unit ? 'pl-7 font-semibold text-gold' : ''}`}
          value={o[key] || ''} onChange={(e) => set({ [key]: Number(e.target.value) })}
        />
      </span>
    </Field>
  );
  const income = (inr: number, credits: number) => {
    const n = videosFor(credits, o.video_credits);
    return n ? `₹${(inr / n).toFixed(2)} income per video` : 'Not enough for one video';
  };
  const enough = (credits: number) => `Enough for ${videosFor(credits, o.video_credits)} videos`;
  const text = (label: string, value: string, max: number, onChange: (v: string) => void) => (
    <Field label={label} hint={`${value.length} / ${max}`}>
      <input className="input" maxLength={max} value={value} lang={lang} aria-label={label} onChange={(e) => onChange(e.target.value)} />
    </Field>
  );

  const publish = () =>
    start(async () => {
      const res = await publishOfferAction(o, live.id).catch(() => ({ error: 'Something went wrong. Reload the page before you try again.' }));
      if (res.error) setError(res.error);
      else router.refresh(); // the new version id gives this form a new key, so it starts fresh
      setConfirming(false);
    });
  const reuse = (row: OfferRow) => {
    set(pick(row));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
      <div className="min-w-0 space-y-4">
        <Panel
          title="Trial" hint="Once per account. After it the monthly plan starts by itself."
          right={
            <button
              type="button" role="switch" aria-checked={o.trial_enabled} aria-label="Offer the trial"
              onClick={() => { set({ trial_enabled: !o.trial_enabled }); setPlan(o.trial_enabled ? 'monthly' : 'trial'); }}
              className={`relative h-7 w-12 shrink-0 rounded-full ${o.trial_enabled ? 'bg-brand' : 'bg-white/15'}`}
            >
              <span className={`absolute top-1 h-5 w-5 rounded-full bg-white transition-[left] ${o.trial_enabled ? 'left-6' : 'left-1'}`} />
            </button>
          }
        >
          {o.trial_enabled ? (
            <div className="grid gap-4 sm:grid-cols-3">
              {num('trial_inr', 'Price today', income(o.trial_inr, o.trial_credits))}
              {num('trial_credits', 'Credits', enough(o.trial_credits))}
              {num('trial_days', 'Days', '1 to 30 days')}
            </div>
          ) : (
            <p className="text-sm text-ink-muted">Off: everybody sees the monthly plan straight away.</p>
          )}
        </Panel>

        <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
          <Panel title="Monthly plan" hint="Charged automatically until the user cancels.">
            <div className="grid gap-4 sm:grid-cols-2">
              {num('monthly_inr', 'Price a month', income(o.monthly_inr, o.monthly_credits))}
              {num('monthly_credits', 'Credits a month', enough(o.monthly_credits))}
            </div>
          </Panel>
          <Panel title="One video" hint="The same for every template.">
            {num('video_credits', 'Credits per video', 'Counts for everybody')}
          </Panel>
        </div>
        {o.video_credits > live.video_credits && (
          <p className="rounded-xl border border-gold/40 bg-gold/10 p-3 text-sm text-gold">
            A video gets more expensive for everybody, also for the {subscribers} {subscribers === 1 ? 'person' : 'people'} who already pay: their {live.monthly_credits} credits then make{' '}
            {videosFor(live.monthly_credits, o.video_credits)} videos instead of {videosFor(live.monthly_credits, live.video_credits)}.
          </p>
        )}

        <Panel
          title="Texts" hint="{credits} {videos} {days} {price} {cost} become the real numbers. {cost} = credits for one video."
          right={<Switch label="Language" value={lang} onChange={setLang} options={[['en', 'English'], ['hi', 'हिन्दी']]} />}
        >
          <Switch label="Plan" value={plan} onChange={setPlan} options={[['trial', 'Trial texts'], ['monthly', 'Monthly texts']]} />
          <div className="grid gap-4 sm:grid-cols-2">
            {text('Badge (optional)', o.texts[lang][plan].badge, TEXT_MAX.badge, (v) => setText('badge', v))}
            {text('Subtitle', o.texts[lang][plan].subtitle, TEXT_MAX.subtitle, (v) => setText('subtitle', v))}
          </div>
          {text('Title', o.texts[lang][plan].title, TEXT_MAX.title, (v) => setText('title', v))}
          <p className="text-sm font-semibold text-ink-2">Benefits (trial and monthly)</p>
          {o.texts[lang].benefits.map((b, i) => <div key={i}>{text(`Benefit ${i + 1}`, b, TEXT_MAX.benefit, (v) => setBenefit(i, v))}</div>)}
          <p className="text-xs text-ink-faint">The payment line and the dates are always made from the real numbers, so they cannot be edited.</p>
        </Panel>

        <section className={`card space-y-3 p-5 ${changes.length ? 'sticky bottom-4 z-10 !border-violet/50 !bg-raised shadow-2xl' : ''}`} aria-live="polite">
          {problems.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-danger">{problems.slice(0, 5).map((p) => <li key={p}>{p}</li>)}</ul>}
          {error && <p className="text-sm text-danger">{error}</p>}
          {changes.length === 0 ? (
            <p className="text-sm text-ink-muted">These prices are live now. Change something to publish a new version.</p>
          ) : (
            <>
              <h2 className="text-base font-bold">{confirming ? 'Publish these changes to the app?' : 'Not published yet'}</h2>
              <ul className="space-y-1 text-sm">
                {changes.map((c) => (
                  <li key={c.label} className="flex flex-wrap gap-2">
                    <span className="w-36 text-ink-muted">{c.label}</span>
                    {c.from && <span className="text-ink-faint line-through">{c.from}</span>}
                    <span className="font-semibold">{c.to}</span>
                  </li>
                ))}
              </ul>
              {confirming && <p className="text-sm text-ink-muted">New users see this at once. {subscribers} {subscribers === 1 ? 'person keeps' : 'people keep'} the plan they already have.</p>}
              <div className="flex flex-wrap gap-2">
                {confirming ? (
                  <>
                    <button type="button" className="btn-primary" disabled={busy} onClick={publish}>{busy ? 'Publishing…' : 'Yes, publish'}</button>
                    <button type="button" className="btn-glass" disabled={busy} onClick={() => setConfirming(false)}>Go back</button>
                  </>
                ) : (
                  <>
                    <button type="button" className="btn-primary" disabled={problems.length > 0} onClick={() => setConfirming(true)}>Publish…</button>
                    <button type="button" className="btn-glass" onClick={() => set(pick(live))}>Undo changes</button>
                  </>
                )}
              </div>
            </>
          )}
        </section>

        <section className="card overflow-x-auto">
          <h2 className="px-4 pt-4 text-base font-bold">History</h2>
          <table className="w-full">
            <thead><tr><th className="th">Published</th><th className="th">Trial</th><th className="th">Monthly</th><th className="th">Per video</th><th className="th">By</th><th className="th" /></tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.id} className="border-t border-line">
                  <td className="td whitespace-nowrap">{dateTime(r.created_at)}</td>
                  <td className="td whitespace-nowrap">{r.trial_enabled ? `₹${r.trial_inr} · ${r.trial_credits} credits · ${r.trial_days} days` : 'Off'}</td>
                  <td className="td whitespace-nowrap">₹{r.monthly_inr} · {r.monthly_credits} credits</td>
                  <td className="td">{r.video_credits}</td>
                  <td className="td max-w-[180px] truncate">{r.by}</td>
                  <td className="td text-right">
                    {i === 0 ? <span className="pill border-ok/50 text-ok">Live</span> : <button type="button" className="btn-glass whitespace-nowrap" onClick={() => reuse(r)}>Use again</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>

      <aside className="space-y-3 xl:sticky xl:top-6">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold">Preview</h2>
          <Switch label="Preview plan" value={plan} onChange={setPlan} options={[['trial', 'Trial'], ['monthly', 'Monthly']]} />
        </div>
        <PhonePreview offer={o} lang={lang} trial={plan === 'trial'} covers={covers} />
      </aside>
    </div>
  );
}

const WORDS = {
  en: {
    trialName: (d: number) => `${d}-day trial`, monthly: 'Monthly plan', today: 'today', month: 'a month', eq: (c: number, v: number) => `${c} credits = ${v} videos`,
    Today: 'Today', now: (c: number) => `${c} credits, use them right away`, then: (c: number) => `${c} credits, then every month`, cancel: 'Cancel anytime',
    before: (d: string, p: number) => `Before ${d} to skip the ₹${p}`, until: 'Your credits work until the month ends', have: '0 credits',
    terms: (t: boolean, a: number, m: number, d: string) => (t ? `₹${a} today. From ${d}, ₹${m} a month is charged automatically until you cancel.` : `₹${m} today, then ₹${m} a month is charged automatically until you cancel.`),
    buy: (t: boolean, a: number, m: number) => (t ? `Start trial for ₹${a}` : `Subscribe for ₹${m} a month`),
  },
  hi: {
    trialName: (d: number) => `${d} दिन का ट्रायल`, monthly: 'मासिक प्लान', today: 'आज', month: 'हर महीने', eq: (c: number, v: number) => `${c} क्रेडिट = ${v} वीडियो`,
    Today: 'आज', now: (c: number) => `${c} क्रेडिट, तुरंत इस्तेमाल करें`, then: (c: number) => `${c} क्रेडिट, फिर हर महीने`, cancel: 'कभी भी कैंसल करें',
    before: (d: string, p: number) => `${d} से पहले करें, तो ₹${p} नहीं कटेंगे`, until: 'क्रेडिट महीना ख़त्म होने तक चलेंगे', have: '0 क्रेडिट',
    terms: (t: boolean, a: number, m: number, d: string) => (t ? `आज ₹${a}। ${d} से हर महीने ₹${m} अपने आप कटेंगे, जब तक आप कैंसल नहीं करते।` : `आज ₹${m}, फिर हर महीने ₹${m} अपने आप कटेंगे, जब तक आप कैंसल नहीं करते।`),
    buy: (t: boolean, a: number, m: number) => (t ? `₹${a} में ट्रायल शुरू करें` : `₹${m} हर महीने पर प्लान लें`),
  },
};

/** The app's paywall (mobile/app/plan.tsx) in small. */
function PhonePreview({ offer: o, lang, trial, covers }: { offer: Offer; lang: Lang; trial: boolean; covers: string[] }) {
  const w = WORDS[lang];
  const t = o.texts[lang][trial ? 'trial' : 'monthly'];
  const credits = trial ? o.trial_credits : o.monthly_credits;
  const price = trial ? o.trial_inr : o.monthly_inr;
  const next = new Date();
  if (trial) next.setDate(next.getDate() + (o.trial_days || 0));
  else next.setMonth(next.getMonth() + 1);
  const date = next.toLocaleDateString(lang === 'hi' ? 'hi-IN' : 'en-GB', { day: 'numeric', month: 'long' });
  const fill = (s: string) => fillText(s, o, trial);
  const line = (dot: string, title: string, body: string, amount?: string) => (
    <div className="flex gap-2.5">
      <span className={`mt-0.5 h-5 w-5 shrink-0 rounded-full ${dot}`} />
      <div className="min-w-0 flex-1">
        <p className="flex justify-between text-[12px] font-semibold"><span>{title}</span><span>{amount}</span></p>
        <p className="text-[10.5px] text-ink-muted">{body}</p>
      </div>
    </div>
  );
  return (
    <div lang={lang} className="mx-auto flex min-h-[690px] w-full max-w-[340px] flex-col overflow-hidden rounded-[34px] border-2 border-lineStrong bg-bg">
      <div className="relative flex h-[178px] items-center justify-center bg-[radial-gradient(60%_90%_at_15%_40%,rgba(255,77,141,0.4),transparent),radial-gradient(60%_90%_at_88%_45%,rgba(124,92,255,0.45),transparent)] pt-3">
        {[1, 2, 0].map((n) => (
          <span
            key={n} aria-hidden
            className={`absolute overflow-hidden rounded-xl border border-lineStrong bg-brand ${n === 0 ? 'h-[160px] w-[90px]' : n === 1 ? 'h-[128px] w-[72px] -translate-x-[76px] -rotate-[8deg] opacity-85' : 'h-[128px] w-[72px] translate-x-[76px] rotate-[8deg] opacity-85'}`}
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {covers[n] && <img src={covers[n]} alt="" className="h-full w-full object-cover" />}
          </span>
        ))}
        <span className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-b from-transparent to-bg" />
        <span className="absolute right-4 top-4 rounded-full border border-gold/40 bg-[#2A2419] px-2.5 py-1 text-[11px] font-semibold text-gold">{w.have}</span>
      </div>
      <div className="-mt-3 flex flex-1 flex-col gap-3 px-4 pb-3 text-center">
        <div className="relative space-y-1.5">
          {t.badge.trim() && <span className="inline-block rounded-full bg-brand px-3 py-1 text-[10px] font-bold uppercase">{fill(t.badge)}</span>}
          <p className="text-[21px] font-extrabold leading-tight">{fill(t.title)}</p>
          <p className="text-[11.5px] text-ink-muted">{fill(t.subtitle)}</p>
        </div>
        <div className="space-y-2.5 rounded-2xl border border-gold/40 bg-gradient-to-br from-gold/15 to-white/[0.05] p-3.5 text-left">
          <div className="flex items-center justify-between border-b border-line pb-2.5">
            <div>
              <p className="text-sm font-bold">{trial ? w.trialName(o.trial_days) : w.monthly}</p>
              <p className="text-[11px] text-ink-2">{w.eq(credits, videosFor(credits, o.video_credits))}</p>
            </div>
            <div className="text-right"><p className="text-[26px] font-extrabold leading-none text-gold">₹{price}</p><p className="text-[10.5px] text-ink-muted">{trial ? w.today : w.month}</p></div>
          </div>
          {line('bg-gold/40', w.Today, w.now(credits), `₹${price}`)}
          {line('bg-violet/60', date, w.then(o.monthly_credits), `₹${o.monthly_inr}`)}
          {line('bg-ok/40', w.cancel, trial ? w.before(date, o.monthly_inr) : w.until)}
        </div>
        <ul className="space-y-1 text-left text-[11.5px] text-ink-2">
          {o.texts[lang].benefits.map((b, i) => <li key={i} className="flex gap-2"><span className="text-ok">✓</span>{fill(b)}</li>)}
        </ul>
      </div>
      <div className="space-y-2 rounded-t-3xl border-t border-line bg-surface p-4 text-center">
        <p className="text-[10.5px] text-ink-2">{w.terms(trial, o.trial_inr, o.monthly_inr, date)}</p>
        <p className="rounded-2xl bg-brand py-3 text-sm font-bold">{w.buy(trial, o.trial_inr, o.monthly_inr)}</p>
      </div>
    </div>
  );
}
