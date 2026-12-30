import type { Billing, OfferTexts } from '@/api/types';
import type { AppLanguage } from '@/store/settings';
import defaults from './defaultTexts.json';

const FALLBACK: Record<AppLanguage, OfferTexts> = defaults;

/** How many whole videos these credits make. */
export const videosFor = (credits: number, videoCredits: number) => Math.floor(credits / Math.max(1, videoCredits));

/** The paywall words from the admin (built-in ones when a language is missing), with {credits}, {price}… filled in. */
export const offerTexts = (prices: Billing['prices'], lang: AppLanguage, trial: boolean) => {
  const all = prices.texts?.[lang] ?? FALLBACK[lang];
  const credits = trial ? prices.trialCredits : prices.monthlyCredits;
  const values: Record<string, string | number> = {
    credits,
    videos: videosFor(credits, prices.videoCredits),
    days: prices.trialDays,
    price: `₹${trial ? prices.trialInr : prices.monthlyInr}`,
    cost: prices.videoCredits,
  };
  const fill = (s: string) => s.replace(/\{(\w+)\}/g, (whole, key: string) => String(values[key] ?? whole));
  const words = trial ? all.trial : all.monthly;
  return { badge: fill(words.badge), title: fill(words.title), subtitle: fill(words.subtitle), benefits: all.benefits.map(fill) };
};
