export const inr = (n: number | null | undefined) =>
  `₹${Number(n ?? 0).toLocaleString('en-IN')}`;

export const num = (n: number | null | undefined) => Number(n ?? 0).toLocaleString('en-IN');

export const usd = (n: number | null | undefined) => `$${Number(n ?? 0).toFixed(2)}`;

const dtf = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
});
export const dateTime = (iso: string | null | undefined) => (iso ? dtf.format(new Date(iso)) : '—');

const df = new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' });
/** A plain date column ('2001-03-14'), shown without any time-zone shift. */
export const dateOnly = (d: string | null | undefined) => (d ? df.format(new Date(`${d.slice(0, 10)}T00:00:00Z`)) : '—');

/** "3 days ago" style, for "last seen". */
export function ago(iso: string | null | undefined): string {
  if (!iso) return '—';
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 90) return 'just now';
  const m = s / 60, h = m / 60, d = h / 24;
  if (m < 60) return `${Math.round(m)} min ago`;
  if (h < 36) return `${Math.round(h)} h ago`;
  if (d < 60) return `${Math.round(d)} days ago`;
  return `${Math.round(d / 30)} months ago`;
}

/** Gift status → plain words + colour, used on the user page and the Overview. */
export const GIFT_STATUS: Record<string, { label: string; tone: string }> = {
  queued: { label: 'Queued', tone: 'text-gold border-gold/40' },
  writing_lyrics: { label: 'Making song', tone: 'text-gold border-gold/40' },
  composing: { label: 'Making song', tone: 'text-gold border-gold/40' },
  rendering: { label: 'Rendering', tone: 'text-violet border-violet/50' },
  preview_ready: { label: 'Preview ready', tone: 'text-pink-soft border-pink/40' },
  paid: { label: 'Paid / HD', tone: 'text-ok border-ok/40' },
  failed: { label: 'Failed', tone: 'text-danger border-danger/40' },
};

/** payments.provider → words. Only google_play is real money; fake = test payment (ALLOW_FAKE_PAYMENTS). */
export const PAY_PROVIDER: Record<string, string> = {
  google_play: 'Google Play', fake: 'Test payment (fake)', credit: 'Free credit / Unlimited', free: 'Free template', voucher: 'Voucher (100% off)',
};
