// Home screen tags (Trending, New, …). Tones = the app's Badge tones (mobile/src/components/primitives.tsx),
// so the admin preview looks like the card in the app. Keep in sync with template_tags.tone (migration 20261217000000).
export const TAG_TONES = ['brand', 'gold', 'pink', 'success', 'light', 'dark'] as const;
export type TagTone = (typeof TAG_TONES)[number];

export type TagRow = {
  id: string; name: string; tone: TagTone; emoji: string; is_active: boolean; uses?: number;
};

export const TONE_LABEL: Record<TagTone, string> = {
  brand: 'Brand', gold: 'Gold', pink: 'Pink', success: 'Green', light: 'White', dark: 'Dark',
};

export const TONE_CLASS: Record<TagTone, string> = {
  brand: 'bg-brand text-white',
  gold: 'bg-gold text-[#2A1A00]',
  pink: 'bg-pink text-white',
  success: 'bg-ok text-[#04240F]',
  light: 'bg-white text-[#1A1030]',
  dark: 'bg-black/75 text-white border border-white/20',
};
