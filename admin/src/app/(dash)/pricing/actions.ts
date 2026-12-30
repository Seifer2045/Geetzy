'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { assertAdmin, audit } from '@/lib/auth';
import { publishOffer } from '@/lib/backend';
import { NUMBER_KEYS, offerChanges, offerProblems, type Offer } from '@/lib/offers';
import { db } from '@/lib/supabase/admin';

const plan = z.object({ badge: z.string().trim(), title: z.string().trim(), subtitle: z.string().trim() });
const texts = z.object({ trial: plan, monthly: plan, benefits: z.array(z.string().trim()).length(3) });
const schema = z.object({
  trial_enabled: z.boolean(),
  trial_inr: z.number(), trial_credits: z.number(), trial_days: z.number(),
  monthly_inr: z.number(), monthly_credits: z.number(), video_credits: z.number(),
  texts: z.object({ en: texts, hi: texts }),
});

/** `seenId` = the version on the admin's screen: nobody overwrites a price another admin has just published. */
export async function publishOfferAction(input: Offer, seenId: number): Promise<{ error?: string }> {
  const admin = await assertAdmin('super');
  const parsed = schema.safeParse(input);
  if (!parsed.success) return { error: 'Some values are missing. Reload the page and try again.' };
  const offer = parsed.data;
  const problem = offerProblems(offer)[0];
  if (problem) return { error: problem };

  const { data: now, error } = await db().from('billing_offers').select('*').order('id', { ascending: false }).limit(1).single();
  if (error) return { error: error.message };
  if (now.id !== seenId) return { error: 'Someone else has just published new prices. Reload the page to see them.' };
  const changes = offerChanges(now as Offer, offer);
  if (!changes.length) return { error: 'Nothing has changed.' };

  const res = await publishOffer(offer, admin.id);
  if (res.error) return { error: res.error };
  const numbers = (o: Offer) => Object.fromEntries([['trial_enabled', o.trial_enabled], ...NUMBER_KEYS.map((k) => [k, o[k]])]);
  await audit(admin.id, 'pricing.publish', { type: 'offer', id: String(res.id) }, { from: numbers(now as Offer), to: numbers(offer), changed: changes.map((c) => c.label) });
  revalidatePath('/pricing');
  return {};
}
