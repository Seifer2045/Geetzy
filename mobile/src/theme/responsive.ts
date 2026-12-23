import { useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { TypographyVariant } from './tokens';

/**
 * Font size + screen size rules (2026-12-06).
 *
 * Text follows the phone's font-size setting, up to a limit: normal text up to 1.3x, titles and tight UI (buttons,
 * chips, tabs, badges, pills) up to 1.15x. AppText applies `FONT_CAP[variant]` by itself; pass `maxScale` to override.
 */
export const FONT_CAP: Record<TypographyVariant, number> = {
  display: 1.15,
  h1: 1.15,
  h2: 1.15,
  h3: 1.15,
  title: 1.3,
  body: 1.3,
  bodyRegular: 1.3,
  bodySm: 1.3,
  label: 1.3,
  caption: 1.3,
  overline: 1.15,
  micro: 1.15,
};

/** Normal text (and text inputs). */
export const FONT_CAP_TEXT = 1.3;
/** Tight UI: buttons, chips, tabs, badges, pills, big numbers. */
export const FONT_CAP_TIGHT = 1.15;

/** Widest a content column gets (tablets, open foldables). Wider screens centre it. */
export const MAX_CONTENT_W = 600;
/** Widest a grid screen (Home, Explore, Library) gets. */
export const MAX_WIDE_W = 1000;
/** Widest a bottom sheet / tab bar gets. */
export const MAX_SHEET_W = 560;

export type Layout = ReturnType<typeof useLayout>;

/** Live screen facts (updates when the font setting changes or the device turns / unfolds). */
export const useLayout = () => {
  const { width, height, fontScale } = useWindowDimensions();
  const shortest = Math.min(width, height);
  /** The font scale text really gets (normal text). */
  const textScale = Math.min(Math.max(fontScale, 1), FONT_CAP_TEXT);
  /** The font scale tight UI really gets. */
  const tightScale = Math.min(Math.max(fontScale, 1), FONT_CAP_TIGHT);
  return {
    width,
    height,
    fontScale,
    textScale,
    tightScale,
    /** Short phones (e.g. 360×640): shrink media, gaps. */
    isShort: height < 700,
    /** Narrow phones (< 360 dp wide). */
    isNarrow: width < 360,
    /** Tablets / open foldables. */
    isTablet: shortest >= 600,
    isLandscape: width > height,
    /** Big text: stack side-by-side items, allow more lines. */
    isLargeText: fontScale > 1.2,
    /** Width of a normal centred content column. */
    contentWidth: Math.min(width, MAX_CONTENT_W),
  };
};

/** A size that must follow the text (row heights in pickers): `base` × the font scale, at most `cap`. */
export const scaledSize = (base: number, fontScale: number, cap = FONT_CAP_TIGHT) =>
  Math.round(base * Math.min(Math.max(fontScale, 1), cap));

/** Grid columns for a container this wide: cards at least `minCard` wide, 2–4 columns. */
export const gridColumns = (containerWidth: number, gap = 12, minCard = 170) =>
  Math.max(2, Math.min(4, Math.floor((containerWidth + gap) / (minCard + gap))));

type MediaOpts = {
  /** Width / height (9:16 portrait video = 9 / 16). */
  aspect: number;
  /** Height used by everything else on the screen (headers, text, buttons), outside the safe-area insets. */
  reserve: number;
  minHeight: number;
  maxHeight: number;
  /** Widest the card may be (defaults to the content width minus side padding). */
  maxWidth?: number;
};

/**
 * Size of a video / picture card from the height that is left over, so the screen fits without scrolling on normal
 * phones. Never smaller than `minHeight` (then the screen scrolls), never bigger than `maxHeight`.
 */
export const useMediaSize = ({ aspect, reserve, minHeight, maxHeight, maxWidth }: MediaOpts) => {
  const { width, height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const free = height - insets.top - insets.bottom - reserve;
  let h = Math.max(minHeight, Math.min(maxHeight, free));
  const widest = maxWidth ?? Math.min(width, MAX_CONTENT_W) - 40;
  let w = h * aspect;
  if (w > widest) {
    w = widest;
    h = w / aspect;
  }
  return { width: Math.round(w), height: Math.round(h) };
};
