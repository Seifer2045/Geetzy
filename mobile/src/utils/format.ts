import { getT } from '@/i18n';

/** 0 = a free template. */
export const formatPrice = (amount: number, currency: 'INR' = 'INR') =>
  amount === 0 ? getT().common.free : currency === 'INR' ? `₹${amount}` : `${amount} ${currency}`;

export const discountPercent = (price: number, original: number | null) =>
  original && original > price ? Math.round(((original - price) / original) * 100) : null;

/** 75.5 -> "1:15.5" (tenths optional) */
export const formatTime = (sec: number, tenths = false) => {
  const s = Math.max(0, sec);
  const m = Math.floor(s / 60);
  const rest = s - m * 60;
  const whole = Math.floor(rest);
  const base = `${m}:${String(whole).padStart(2, '0')}`;
  return tenths ? `${base}.${Math.floor((rest - whole) * 10)}` : base;
};

export const greeting = (date = new Date()) => {
  const h = date.getHours();
  const t = getT().format;
  if (h < 12) return t.goodMorning;
  if (h < 17) return t.goodAfternoon;
  return t.goodEvening;
};

export const initials = (name: string) =>
  name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p.charAt(0).toUpperCase())
    .join('');

export const clamp = (v: number, min: number, max: number) => Math.min(max, Math.max(min, v));

/** "10 Dec" / "10 दिस॰" */
export const shortDate = (iso: string) => {
  const d = new Date(iso);
  return `${d.getDate()} ${getT().format.monthsShort[d.getMonth()]}`;
};

/** "1 December 2026" / "1 दिसंबर 2026" (month 1–12). */
export const longDate = (day: number, month: number, year?: number | null) =>
  `${day} ${getT().format.months[month - 1] ?? ''}${year ? ` ${year}` : ''}`;

/** "4 January" / "4 जनवरी" (payment dates). */
export const dayMonth = (iso: string) => {
  const d = new Date(iso);
  return longDate(d.getDate(), d.getMonth() + 1);
};

/** Days left until `iso` (at least 1 while it has not passed). */
export const daysLeft = (iso: string, now = Date.now()) => Math.max(1, Math.ceil((new Date(iso).getTime() - now) / 86_400_000));

/** "2m", "1h", "Yesterday", "5d", "10 Dec" (notification times). */
export const timeAgo = (iso: string, now = Date.now()) => {
  const t = getT().format;
  const min = Math.max(0, Math.floor((now - new Date(iso).getTime()) / 60_000));
  if (min < 1) return t.now;
  if (min < 60) return t.minutesShort(min);
  const h = Math.floor(min / 60);
  if (h < 24) return t.hoursShort(h);
  const d = Math.floor(h / 24);
  if (d === 1) return t.yesterday;
  if (d < 7) return t.daysShort(d);
  return shortDate(iso);
};
