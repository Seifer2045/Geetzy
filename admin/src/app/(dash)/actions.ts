'use server';

import { revalidateTag } from 'next/cache';
import { assertAdmin } from '@/lib/auth';

/** "Refresh" on the Overview: drop its 60 s cache (tag 'overview', page.tsx), so the next render recounts the stats now. */
export async function refreshOverview(): Promise<{ ok: boolean }> {
  await assertAdmin();
  revalidateTag('overview');
  return { ok: true };
}
