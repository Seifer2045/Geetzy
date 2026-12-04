import type { IconName } from '@/components/Icon';
import type { Language, Mood, MusicStyle, Occasion, Relationship, Singer, Trait } from '@/api/types';
import { getAppLanguage, getT, type Messages } from '@/i18n';

/**
 * Gives each item a `label` read from the CURRENT app language every time it is used (so lists defined here switch
 * between English and Hindi without being rebuilt). Labels are never sent to the backend, only the ids.
 */
const withLabels = <T extends { id: string }>(items: T[], pick: (t: Messages) => Record<string, string>): (T & { label: string })[] =>
  items.map((item) => Object.defineProperty({ ...item }, 'label', { get: () => pick(getT())[item.id] ?? item.id, enumerable: true }) as T & { label: string });

export const OCCASIONS = withLabels<{ id: Occasion; icon: IconName; colors: readonly [string, string]; soon?: boolean }>(
  [
    { id: 'birthday', icon: 'cake', colors: ['#FF4D8D', '#C2185B'] },
    { id: 'anniversary', icon: 'heart', colors: ['#FF8A5C', '#E0306E'] },
    // slug 'apology' = the "Couple" category since 2026-12-03 (slug kept for old gifts and saved templates)
    { id: 'apology', icon: 'heart', colors: ['#FF4D8D', '#C04CF0'] },
    { id: 'festival', icon: 'diya', colors: ['#FFC857', '#E07A00'], soon: true },
  ],
  (t) => t.catalog.occasions,
);

const CATEGORY_ICONS: Record<string, IconName> = { birthday: 'cake', anniversary: 'heart', apology: 'heart', festival: 'diya' };

/**
 * The admin can still type an emoji for a category or tag, but the app never shows emoji: it turns the
 * emoji (or the name) into one of our line icons. Unknown ones get the sparkle.
 */
const EMOJI_ICONS: [string[], IconName][] = [
  [['🔥'], 'flame'],
  [['🎂', '🍰', '🧁', '🎈'], 'cake'],
  [['❤', '💑', '💕', '💖', '💗', '💘', '💞', '😍', '🥰', '💍', '💌'], 'heart'],
  [['🪔', '🎆', '🎇', '🕯'], 'diya'],
  [['📼', '📻', '🕹'], 'cassette'],
  [['⭐', '🌟', '💫', '🏆'], 'star'],
  [['⚡', '🚀'], 'bolt'],
  [['🎵', '🎶', '🎤', '🎧', '🎸', '🥁'], 'music'],
  [['📷', '📸', '🖼'], 'image'],
  [['🎬', '🎥', '📽'], 'film'],
  [['😀', '😃', '😄', '😁', '😊', '🙂', '😂'], 'smile'],
  [['✨', '🎉', '🎊', '🎁'], 'sparkle'],
];
const iconForEmoji = (emoji?: string | null): IconName | null => {
  if (!emoji) return null;
  return EMOJI_ICONS.find(([list]) => list.some((e) => emoji.includes(e)))?.[1] ?? null;
};

/** Icon for a category: built-in slugs first, then the admin's emoji, else the sparkle. */
export const categoryIcon = (slug: string, emoji?: string | null): IconName => CATEGORY_ICONS[slug] ?? iconForEmoji(emoji) ?? 'sparkle';

const TAG_ICONS: Record<string, IconName> = {
  trending: 'flame', hot: 'flame', popular: 'flame',
  new: 'sparkle', fresh: 'sparkle',
  amazing: 'star', best: 'star', top: 'star', premium: 'star',
  retro: 'cassette', vintage: 'cassette',
  love: 'heart', romantic: 'heart',
  music: 'music', fast: 'bolt', viral: 'bolt',
};
/** Icon for a Home tag (Trending, New, …): by name, then by the admin's emoji. No icon when nothing fits. */
export const tagIcon = (tag: { name: string; emoji?: string | null }): IconName | undefined =>
  TAG_ICONS[tag.name.trim().toLowerCase()] ?? iconForEmoji(tag.emoji) ?? undefined;

export const occasionLabel = (o: Occasion) => OCCASIONS.find((x) => x.id === o)?.label ?? o;

/**
 * Category name to show: the admin's name, except that in Hindi the built-in categories (birthday, anniversary,
 * couple, festival) use our Hindi word. Other admin categories show as the admin wrote them.
 */
export const categoryName = (slug: string, name: string) => (getAppLanguage() === 'hi' ? (getT().catalog.occasions[slug] ?? name) : name);

export const MOODS = withLabels<{ id: Mood; icon: IconName }>(
  [
    { id: 'happy', icon: 'smile' },
    { id: 'filmy', icon: 'star' },
    { id: 'romantic', icon: 'heart' },
    { id: 'party', icon: 'bolt' },
  ],
  (t) => t.catalog.moods,
);

export const SINGERS = withLabels<{ id: Singer }>(
  [
    { id: 'female' },
    { id: 'male' },
    { id: 'duet' },
  ],
  (t) => t.catalog.singers,
);

// ---- Personal song choices (ids match backend/app/schemas.py and services/song_prompt.py)
export const LANGUAGES = withLabels<{ id: Language }>(
  [
    { id: 'hinglish' },
    { id: 'hindi' },
    { id: 'english' },
    { id: 'punjabi' },
    { id: 'tamil' },
    { id: 'telugu' },
  ],
  (t) => t.catalog.languages,
);

export const MUSIC_STYLES = withLabels<{ id: MusicStyle }>(
  [
    { id: 'bollywood_pop' },
    { id: 'punjabi_bhangra' },
    { id: 'acoustic' },
    { id: 'lofi' },
    { id: 'edm_party' },
    { id: 'sufi' },
    { id: 'ballad' },
  ],
  (t) => t.catalog.musicStyles,
);

export const RELATIONSHIPS = withLabels<{ id: Relationship }>(
  [
    { id: 'friend' },
    { id: 'partner' },
    { id: 'mom' },
    { id: 'dad' },
    { id: 'sibling' },
    { id: 'colleague' },
    { id: 'relative' },
  ],
  (t) => t.catalog.relationships,
);

export const TRAITS = withLabels<{ id: Trait }>(
  [
    { id: 'funny' },
    { id: 'caring' },
    { id: 'foodie' },
    { id: 'always_late' },
    { id: 'dancer' },
    { id: 'traveller' },
    { id: 'gamer' },
    { id: 'bookworm' },
    { id: 'sporty' },
    { id: 'shy' },
  ],
  (t) => t.catalog.traits,
);

export const MAX_TRAITS = 3;
export const MAX_IDEA = 150;
