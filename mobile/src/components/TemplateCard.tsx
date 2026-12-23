import { memo } from 'react';
import { StyleSheet, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import type { Template } from '@/api/types';
import { useT } from '@/i18n';
import { colors, FONT_CAP_TIGHT, radius, spacing } from '@/theme';
import { AppText } from './AppText';
import { Icon, PlayGlyph } from './Icon';
import { PreviewMedia } from './PreviewMedia';
import { PressableScale } from './PressableScale';
import { Badge } from './primitives';
import { tagIcon } from '@/constants/catalog';
import { usePeek } from '@/hooks/usePeek';

/** Previews are 9:16 phone videos: the card shows the whole frame, nothing cropped. */
export const TEMPLATE_ASPECT = 16 / 9;

type Props = {
  template: Template;
  width: number;
  /** Media height. Default: the full 9:16 frame. */
  height?: number;
  onPress?: (t: Template) => void;
  selected?: boolean;
};

/** Tap = open the template. Long-press = play its preview once, silently, in the card (hooks/usePeek; never on its own). */
export const TemplateCard = memo(({ template, width, height, onPress, selected }: Props) => {
  const t = useT();
  const mediaH = height ?? Math.round(width * TEMPLATE_ASPECT);
  const video = template.previewType !== 'image' && template.previewUrl?.startsWith('http') ? template.previewUrl : null;
  const peek = usePeek(template.id, !!video);
  const live = peek.playing;
  const photos = template.photosMin === template.photosMax ? `${template.photosMax}` : `${template.photosMin}–${template.photosMax}`;
  const tag = template.tag;

  return (
    <PressableScale
      onPress={() => onPress?.(template)}
      onLongPress={peek.start}
      delayLongPress={350}
      accessibilityRole="button"
      accessibilityLabel={t.components.templateCard.a11y(template.name)}
      accessibilityHint={video ? t.components.templateCard.peekHint : undefined}
      accessibilityActions={video ? [{ name: 'longpress', label: t.components.templateCard.peekHint }] : undefined}
      onAccessibilityAction={(e) => e.nativeEvent.actionName === 'longpress' && peek.start()}
      style={{ width }}
    >
      <View style={[styles.media, { height: mediaH }, selected && styles.selected]}>
        <PreviewMedia
          colors={template.colors}
          posterUri={template.thumbUrl ?? (template.previewType === 'image' ? template.previewUrl : null)}
          videoUri={video}
          playing={live}
          cache
          onEnd={peek.stop}
        />
        {/* soft shade only where the badges sit, so the preview itself stays clear */}
        <LinearGradient colors={SHADE_BOTTOM} style={styles.shadeBottom} pointerEvents="none" />

        {/* the admin's tag for this template on the Home list (Trending, New, …) */}
        {tag ? (
          <View style={styles.tag} pointerEvents="none">
            <Badge label={tag.name.toUpperCase()} icon={tagIcon(tag)} tone={tag.tone} />
          </View>
        ) : null}

        {!live ? (
          <View style={styles.playWrap} pointerEvents="none">
            <View style={styles.play}>
              <PlayGlyph size={16} />
            </View>
          </View>
        ) : null}

        <View style={styles.bottom}>
          <View style={styles.glassPill}>
            {live ? <View style={styles.liveDot} /> : <Icon name="clock" size={11} />}
            <AppText variant="micro" maxScale={1.1}>{`0:${String(template.durationSec).padStart(2, '0')}`}</AppText>
          </View>
          {template.trending && !tag ? (
            <View style={styles.glassPill}>
              <Icon name="bolt" size={11} color={colors.gold} />
              <AppText variant="micro" maxScale={1.1} numberOfLines={1} style={{ flexShrink: 1 }}>
                {t.components.templateCard.hot}
              </AppText>
            </View>
          ) : null}
        </View>
      </View>

      <View style={styles.info}>
        <AppText variant="label" style={styles.name} numberOfLines={1} maxScale={FONT_CAP_TIGHT}>
          {template.name}
        </AppText>
        <AppText variant="caption" color="muted" numberOfLines={1} maxScale={FONT_CAP_TIGHT} style={styles.meta}>
          {t.components.templateCard.meta(photos)}
        </AppText>
      </View>
    </PressableScale>
  );
});
TemplateCard.displayName = 'TemplateCard';

const SHADE_BOTTOM = ['rgba(0,0,0,0)', 'rgba(0,0,0,0.5)'] as const;

const styles = StyleSheet.create({
  media: {
    borderRadius: radius.xl,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  selected: { borderWidth: 2, borderColor: colors.text },
  shadeBottom: { position: 'absolute', bottom: 0, left: 0, right: 0, height: 64 },
  tag: {
    position: 'absolute',
    top: 10,
    left: 10,
    right: 10,
    alignItems: 'flex-start',
    shadowColor: '#000',
    shadowOpacity: 0.35,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
    elevation: 3,
  },
  bottom: { position: 'absolute', bottom: 10, left: 10, right: 10, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 6 },
  glassPill: {
    flexShrink: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: 'rgba(10,10,15,0.55)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.14)',
    borderRadius: radius.sm,
    paddingHorizontal: 7,
    paddingVertical: 3,
  },
  liveDot: { width: 6, height: 6, borderRadius: 3, backgroundColor: colors.pink },
  playWrap: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  play: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: 'rgba(10,10,15,0.45)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.35)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingLeft: 2,
  },
  // Grows with the font size (no fixed height), so the name never spills into the next grid row.
  info: { paddingTop: spacing.sm, paddingBottom: 2, paddingHorizontal: 2 },
  name: { fontSize: 14, lineHeight: 19 },
  meta: { fontSize: 11, lineHeight: 15, marginTop: 1 },
});
