// The plan offer (Plans & pricing). Same limits as backend/app/services/offers.py, which checks everything again.

export const LANGS = ['en', 'hi'] as const;
export type Lang = (typeof LANGS)[number];
export type PlanTexts = { badge: string; title: string; subtitle: string };
export type OfferTexts = { trial: PlanTexts; monthly: PlanTexts; benefits: string[] };
export type Offer = {
  trial_enabled: boolean;
  trial_inr: number;
  trial_credits: number;
  trial_days: number;
  monthly_inr: number;
  monthly_credits: number;
  video_credits: number;
  texts: Record<Lang, OfferTexts>;
};
export type OfferRow = Offer & { id: number; created_at: string; by: string };

export const NUMBERS = {
  trial_inr: { label: 'Trial price', max: 5000, unit: '₹' },
  trial_credits: { label: 'Trial credits', max: 100_000, unit: '' },
  trial_days: { label: 'Trial days', max: 30, unit: '' },
  monthly_inr: { label: 'Monthly price', max: 15_000, unit: '₹' },
  monthly_credits: { label: 'Monthly credits', max: 100_000, unit: '' },
  video_credits: { label: 'Credits per video', max: 10_000, unit: '' },
} as const;
export type NumberKey = keyof typeof NUMBERS;
export const NUMBER_KEYS = Object.keys(NUMBERS) as NumberKey[];

export const TEXT_MAX = { badge: 24, title: 60, subtitle: 90, benefit: 60 } as const;
const TOKENS = ['credits', 'videos', 'days', 'price', 'cost'];

export const videosFor = (credits: number, perVideo: number) => (perVideo > 0 ? Math.floor(credits / perVideo) : 0);

/** {credits}, {price}… → the real numbers (same as mobile/src/billing/texts.ts). */
export function fillText(text: string, o: Offer, trial: boolean): string {
  const credits = trial ? o.trial_credits : o.monthly_credits;
  const values: Record<string, string | number> = {
    credits, videos: videosFor(credits, o.video_credits), days: o.trial_days, price: `₹${trial ? o.trial_inr : o.monthly_inr}`, cost: o.video_credits,
  };
  return text.replace(/\{(\w+)\}/g, (whole, key: string) => String(values[key] ?? whole));
}

/** Everything that stops publishing, in plain words. */
export function offerProblems(o: Offer): string[] {
  const out: string[] = [];
  for (const k of NUMBER_KEYS) {
    const { label, max } = NUMBERS[k];
    if (!Number.isInteger(o[k]) || o[k] < 1 || o[k] > max) out.push(`${label}: a whole number from 1 to ${max.toLocaleString('en-IN')}.`);
  }
  if (o.trial_inr >= o.monthly_inr) out.push('The trial must cost less than the monthly plan.');
  if (Math.min(o.trial_credits, o.monthly_credits) < o.video_credits) out.push('Each plan needs enough credits for at least one video.');
  for (const lang of LANGS) {
    const name = lang === 'en' ? 'English' : 'Hindi';
    const t = o.texts[lang];
    const lines: [string, string, number, boolean][] = [
      ...(['trial', 'monthly'] as const).flatMap((plan) =>
        (['badge', 'title', 'subtitle'] as const).map((k): [string, string, number, boolean] => [`${name}, ${plan} ${k}`, t[plan][k], TEXT_MAX[k], k === 'badge']),
      ),
      ...t.benefits.map((b, i): [string, string, number, boolean] => [`${name}, benefit ${i + 1}`, b, TEXT_MAX.benefit, false]),
    ];
    for (const [where, text, max, optional] of lines) {
      if (!text.trim() && !optional) out.push(`${where} is empty.`);
      if (text.length > max) out.push(`${where}: at most ${max} letters.`);
      const bad = [...text.matchAll(/\{([^{}]*)\}/g)].find((m) => !TOKENS.includes(m[1]));
      if (bad) out.push(`${where}: ${bad[0]} is not known. Use {credits} {videos} {days} {price} {cost}.`);
    }
  }
  return out;
}

/** Old → new, for the confirm box. */
export function offerChanges(a: Offer, b: Offer): { label: string; from: string; to: string }[] {
  const out: { label: string; from: string; to: string }[] = [];
  if (a.trial_enabled !== b.trial_enabled) out.push({ label: 'Trial', from: a.trial_enabled ? 'On' : 'Off', to: b.trial_enabled ? 'On' : 'Off' });
  for (const k of NUMBER_KEYS) if (a[k] !== b[k]) out.push({ label: NUMBERS[k].label, from: `${NUMBERS[k].unit}${a[k]}`, to: `${NUMBERS[k].unit}${b[k]}` });
  for (const lang of LANGS) if (textsKey(a, lang) !== textsKey(b, lang)) out.push({ label: lang === 'en' ? 'English texts' : 'Hindi texts', from: '', to: 'changed' });
  return out;
}

/** Postgres does not keep the order of JSON keys, so compare the lines in a fixed order. */
const textsKey = (o: Offer, lang: Lang) => {
  const t = o.texts[lang];
  return JSON.stringify([t.trial.badge, t.trial.title, t.trial.subtitle, t.monthly.badge, t.monthly.title, t.monthly.subtitle, ...t.benefits]);
};
