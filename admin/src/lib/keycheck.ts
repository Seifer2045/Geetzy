import 'server-only';
import Anthropic from '@anthropic-ai/sdk';

/** Cheap "is this key accepted?" calls, run BEFORE a new key is saved. null = no safe test exists. */
export async function testKey(provider: string, key: string): Promise<boolean | null> {
  try {
    if (provider === 'elevenlabs') {
      // only an explicit "invalid key" answer counts as bad (restricted keys may lack permission for /models)
      const r = await fetch('https://api.elevenlabs.io/v1/models', { headers: { 'xi-api-key': key }, cache: 'no-store' });
      if (r.ok) return true;
      const body = await r.text();
      return !(r.status === 401 && /invalid_api_key/i.test(body));
    }
    if (provider === 'anthropic') {
      // listing models is free; only an explicit 401 counts as a bad key (a key without that permission may still work)
      try {
        await new Anthropic({ apiKey: key, maxRetries: 0, timeout: 15_000 }).models.list({ limit: 1 });
        return true;
      } catch (e) {
        return !(e instanceof Anthropic.AuthenticationError);
      }
    }
    if (provider === 'unsplash') {
      // one tiny list call with the access key: 401 = bad key (403 = hourly limit, but the key itself is fine)
      const r = await fetch('https://api.unsplash.com/photos?per_page=1', {
        headers: { Authorization: `Client-ID ${key}`, 'Accept-Version': 'v1' }, cache: 'no-store',
      });
      return r.status !== 401;
    }
    if (provider === 'shotstack') return (await shotstackEnv(key)) !== null;
    return null;
  } catch {
    return false;
  }
}

/**
 * Which Shotstack env a key belongs to: 'v1' (production, paid) or 'stage' (free sandbox). null = rejected by both.
 * Status of a render id that does not exist: a good key gets 400/404, a wrong key 403 (tested 2026-11-29).
 * A key only works on its own env, so the backend's SHOTSTACK_ENV must be set to the answer. Production is checked first.
 */
export async function shotstackEnv(key: string): Promise<'v1' | 'stage' | null> {
  for (const env of ['v1', 'stage'] as const) {
    try {
      const r = await fetch(`https://api.shotstack.io/edit/${env}/render/00000000-0000-0000-0000-000000000000`, {
        headers: { 'x-api-key': key }, cache: 'no-store',
      });
      if (r.status !== 401 && r.status !== 403) return env;
    } catch {
      /* try the other env */
    }
  }
  return null;
}
