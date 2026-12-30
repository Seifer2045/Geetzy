import 'server-only';
import type { Offer } from '@/lib/offers';
import { db } from '@/lib/supabase/admin';

/** Asks the FastAPI backend to check a video design (Shotstack JSON from Shotstack Studio, a starter or the analyzer). */
export async function validateMovieJson(movie: unknown, photosMin: number, photosMax: number): Promise<string[]> {
  const base = process.env.BACKEND_URL;
  const secret = process.env.INTERNAL_SECRET;
  if (!base || !secret) {
    return ['The admin needs BACKEND_URL and INTERNAL_SECRET in its environment to check the JSON (see docs/ADMIN_SETUP.md).'];
  }
  try {
    const res = await fetch(`${base.replace(/\/$/, '')}/internal/movie/validate`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-internal-secret': secret },
      body: JSON.stringify({ movie, photos_min: photosMin, photos_max: photosMax }),
      cache: 'no-store',
    });
    if (!res.ok) return [`The backend could not check the JSON (${res.status}). Is it deployed with the latest code?`];
    const data = (await res.json()) as { errors?: string[] };
    return data.errors ?? [];
  } catch {
    return ['Could not reach the backend to check the JSON. Try again.'];
  }
}

/**
 * Stops a user's Razorpay autopay before they are blocked or deleted, so nobody pays for an account they cannot use.
 * Returns an error text, or null when it is safe to go on (also when the user has no plan: then nothing is called).
 */
export async function stopPlan(userId: string): Promise<string | null> {
  const { data, error } = await db().from('subscriptions').select('id').eq('user_id', userId)
    .in('status', ['creating', 'created', 'authenticated', 'active', 'pending']).limit(1);
  // PGRST205 = the table does not exist yet (migration 20261228000000_credits.sql not applied): no plans at all.
  if (error) return ['PGRST205', '42P01'].includes(error.code) ? null : `Could not check the user's plan: ${error.message}`;
  if (!data.length) return null;
  const base = process.env.BACKEND_URL;
  const secret = process.env.INTERNAL_SECRET;
  if (!base || !secret) return 'This user has an autopay plan. The admin needs BACKEND_URL and INTERNAL_SECRET to stop it first.';
  try {
    const res = await fetch(`${base.replace(/\/$/, '')}/internal/users/${encodeURIComponent(userId)}/stop-plan`, {
      method: 'POST', headers: { 'x-internal-secret': secret }, cache: 'no-store', signal: AbortSignal.timeout(30_000),
    });
    return res.ok ? null : `The user's autopay could not be stopped (${res.status}), so nothing was changed. Try again.`;
  } catch {
    return "Could not reach the backend to stop the user's autopay, so nothing was changed. Try again.";
  }
}

export type PresetSummary = { id: string; name: string; style: string; occasion: string; photos_min: number; photos_max: number; description: string };
export type Preset = PresetSummary & { movie: unknown };

async function internal<T>(path: string): Promise<T | null> {
  const base = process.env.BACKEND_URL;
  const secret = process.env.INTERNAL_SECRET;
  if (!base || !secret) return null;
  try {
    const res = await fetch(`${base.replace(/\/$/, '')}${path}`, { headers: { 'x-internal-secret': secret }, cache: 'no-store' });
    return res.ok ? ((await res.json()) as T) : null;
  } catch {
    return null;
  }
}

/** The starter templates (royal birthday, romantic anniversary…). null = the backend could not be reached. */
export async function fetchPresets(): Promise<PresetSummary[] | null> {
  const data = await internal<{ presets: PresetSummary[] }>('/internal/presets');
  return data ? data.presets : null;
}

export async function fetchPreset(id: string): Promise<Preset | null> {
  return internal<Preset>(`/internal/presets/${encodeURIComponent(id)}`);
}

export type FixResult = { movie: unknown; errors: string[]; changed: boolean; note: string; error?: string };

/** "Fix with AI": Claude repairs a pasted design on the backend. `error` is a plain message when it cannot (key missing, limit reached…). */
export async function fixMovieJson(movie: string, photosMin: number, photosMax: number): Promise<FixResult> {
  const base = process.env.BACKEND_URL;
  const secret = process.env.INTERNAL_SECRET;
  const none = { movie: null, errors: [], changed: false, note: '' };
  if (!base || !secret) return { ...none, error: 'The admin needs BACKEND_URL and INTERNAL_SECRET in its environment (see docs/ADMIN_SETUP.md).' };
  try {
    const res = await fetch(`${base.replace(/\/$/, '')}/internal/movie/fix`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-internal-secret': secret },
      body: JSON.stringify({ movie, photos_min: photosMin, photos_max: photosMax }),
      cache: 'no-store',
      signal: AbortSignal.timeout(115_000),
    });
    if (!res.ok) return { ...none, error: `The backend could not fix the JSON (${res.status}). Is it deployed with the latest code?` };
    const data = (await res.json()) as { movie: unknown; errors?: string[]; changed?: boolean; note?: string; error?: string | null };
    if (data.error) return { ...none, error: data.error };
    return { movie: data.movie, errors: data.errors ?? [], changed: !!data.changed, note: data.note ?? '' };
  } catch {
    return { ...none, error: 'Fix with AI took too long or could not reach the backend. Try again.' };
  }
}

export type TestPushResult = { devices: number; sent: number; errors: string[] };

/** "Send test to me": the campaign's push to one user's phones (the admin's own account in the app). */
export async function sendTestPush(campaignId: string, userId: string): Promise<TestPushResult> {
  const base = process.env.BACKEND_URL;
  const secret = process.env.INTERNAL_SECRET;
  if (!base || !secret) return { devices: 0, sent: 0, errors: ['The admin needs BACKEND_URL and INTERNAL_SECRET (see docs/ADMIN_SETUP.md).'] };
  try {
    const res = await fetch(
      `${base.replace(/\/$/, '')}/internal/campaigns/${encodeURIComponent(campaignId)}/test?user=${encodeURIComponent(userId)}`,
      { method: 'POST', headers: { 'x-internal-secret': secret }, cache: 'no-store', signal: AbortSignal.timeout(30_000) },
    );
    if (!res.ok) return { devices: 0, sent: 0, errors: [`The backend answered ${res.status}. Is it deployed with the latest code?`] };
    return (await res.json()) as TestPushResult;
  } catch {
    return { devices: 0, sent: 0, errors: ['Could not reach the backend. Try again.'] };
  }
}

/** Publishes new prices and paywall texts. The backend makes the Razorpay plan first; if that fails nothing changes. */
export async function publishOffer(offer: Offer, adminId: string): Promise<{ id?: number; error?: string }> {
  const base = process.env.BACKEND_URL;
  const secret = process.env.INTERNAL_SECRET;
  if (!base || !secret) return { error: 'The admin needs BACKEND_URL and INTERNAL_SECRET (see docs/ADMIN_SETUP.md).' };
  try {
    const res = await fetch(`${base.replace(/\/$/, '')}/internal/billing/offers`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-internal-secret': secret },
      body: JSON.stringify({ ...offer, admin_id: adminId }),
      cache: 'no-store',
      signal: AbortSignal.timeout(30_000),
    });
    if (res.ok) return (await res.json()) as { id: number };
    const detail = ((await res.json().catch(() => null)) as { detail?: unknown } | null)?.detail;
    const first = Array.isArray(detail) ? (detail[0] as { msg?: string } | undefined)?.msg : detail;
    return { error: `Nothing was published (${res.status}). ${typeof first === 'string' ? first : 'Is the backend deployed with the latest code?'}` };
  } catch {
    return { error: 'Could not reach the backend. Reload this page to see if the new prices are live before you try again.' };
  }
}
