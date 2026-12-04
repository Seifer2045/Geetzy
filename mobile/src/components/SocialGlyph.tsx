import { memo } from 'react';
import Svg, { Circle, Defs, LinearGradient, Path, Rect, Stop } from 'react-native-svg';

/** Brand colours of the share targets (only used on their own buttons). */
export const SOCIAL = {
  whatsapp: '#25D366',
  instagram: '#E1306C',
  instagramGradient: ['#FEDA75', '#FA7E1E', '#D62976', '#962FBF', '#4F5BD5'],
} as const;

type GlyphProps = { size?: number; color?: string };

/** Outline marks on a 24 grid (Tabler "brand" icons, MIT), same stroke as our Icon set. */
export const WhatsAppGlyph = memo(({ size = 22, color = SOCIAL.whatsapp }: GlyphProps) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round">
    <Path d="M3 21l1.65-3.8a9 9 0 1 1 3.4 2.9L3 21" />
    <Path d="M9 10a.5.5 0 0 0 1 0V9a.5.5 0 0 0-1 0v1a5 5 0 0 0 5 5h1a.5.5 0 0 0 0-1h-1a.5.5 0 0 0 0 1" />
  </Svg>
));

export const InstagramGlyph = memo(({ size = 22, color = SOCIAL.instagram }: GlyphProps) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round">
    <Rect x={4} y={4} width={16} height={16} rx={4.5} />
    <Circle cx={12} cy={12} r={3.6} />
    <Path d="M16.6 7.4v.01" strokeWidth={2.6} />
  </Svg>
));

/**
 * The round "story" avatar: Instagram = full rainbow ring, WhatsApp status = green ring cut into segments
 * (how each app draws an unseen story / status). The glyph sits inside on a dark disc.
 */
export const StoryRing = memo(({ kind, size = 52 }: { kind: 'instagram' | 'whatsapp'; size?: number }) => {
  const r = size / 2 - 2;
  const c = size / 2;
  const circumference = 2 * Math.PI * r;
  const segments = 4;
  const gap = 5;
  const dash = circumference / segments - gap;
  const id = `ring-${kind}`;
  return (
    <Svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
      <Defs>
        <LinearGradient id={id} x1="0" y1="1" x2="1" y2="0">
          {SOCIAL.instagramGradient.map((col, i) => (
            <Stop key={col} offset={i / (SOCIAL.instagramGradient.length - 1)} stopColor={col} />
          ))}
        </LinearGradient>
      </Defs>
      {kind === 'instagram' ? (
        <Circle cx={c} cy={c} r={r} stroke={`url(#${id})`} strokeWidth={2.6} fill="none" />
      ) : (
        <Circle
          cx={c}
          cy={c}
          r={r}
          stroke={SOCIAL.whatsapp}
          strokeWidth={2.6}
          fill="none"
          strokeDasharray={`${dash} ${gap}`}
          strokeLinecap="round"
          transform={`rotate(-90 ${c} ${c})`}
        />
      )}
      <Circle cx={c} cy={c} r={r - 4.5} fill="rgba(255,255,255,0.07)" />
    </Svg>
  );
});
