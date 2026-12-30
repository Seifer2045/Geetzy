import 'server-only';
import { db } from '@/lib/supabase/admin';

/** Credits one video costs now (Plans & pricing). 50 until the migration 20261229000000_billing_offers.sql has run. */
export async function videoCredits(): Promise<number> {
  const { data } = await db().from('billing_offers').select('video_credits').order('id', { ascending: false }).limit(1).maybeSingle();
  return data?.video_credits ?? 50;
}
