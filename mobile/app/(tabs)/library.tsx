import { memo, useMemo, useState } from 'react';
import { RefreshControl, ScrollView, Share, StyleSheet, useWindowDimensions, View } from 'react-native';
import { router } from 'expo-router';
import { LinearGradient } from 'expo-linear-gradient';
import Animated from 'react-native-reanimated';
import { useLibrary } from '@/api/hooks';
import type { LibraryItem } from '@/api/types';
import {
  AppText,
  Badge,
  Chip,
  GradientFill,
  Icon,
  IconButton,
  PlayGlyph,
  PressableScale,
  PreviewMedia,
  Screen,
  SectionHeader,
  TAB_BAR_SPACE,
  TEMPLATE_ASPECT,
  showAlert,
  BrandLoader,
  LoadingView,
} from '@/components';
import { peekScrollProps, usePeek } from '@/hooks/usePeek';
import { getT, useT } from '@/i18n';
import { colors, enterUp, FONT_CAP_TIGHT, fonts, gridColumns, MAX_WIDE_W, radius, screenPadding, spacing, stagger } from '@/theme';
import { librarySubtitle, libraryTitle } from '@/utils/libraryText';

type Filter = 'all' | 'video' | 'photo' | 'draft';

/** Badge colour per status; the badge text comes from `t.library.status`. */
const STATUS_TONE: Record<LibraryItem['status'], 'success' | 'gold' | 'pink' | 'light' | 'muted'> = {
  hd: 'success',
  preview: 'gold',
  making: 'pink',
  failed: 'muted',
  photo: 'light',
  draft: 'muted',
};

const showActions = (item: LibraryItem) => {
  const t = getT();
  const title = libraryTitle(item);
  showAlert(title, librarySubtitle(item), [
    { text: t.library.shareWhatsApp, onPress: () => void Share.share({ message: t.library.shareMessage(title) }) },
    { text: t.library.rename },
    { text: t.common.delete, style: 'destructive' },
    { text: t.common.cancel, style: 'cancel' },
  ], { tone: 'info' });
};

export default function Library() {
  const t = useT();
  const { width } = useWindowDimensions();
  const { data = [], isLoading, refetch, isRefetching } = useLibrary();
  const [filter, setFilter] = useState<Filter>('all');
  // 2 columns on phones, 3–4 on tablets / open foldables (the column is centred at MAX_WIDE_W).
  const inner = Math.min(width, MAX_WIDE_W) - screenPadding * 2;
  const columns = gridColumns(inner, GRID_GAP);
  const cardW = Math.floor((inner - GRID_GAP * (columns - 1)) / columns);

  const counts = useMemo(
    () => ({
      all: data.length,
      video: data.filter((d) => d.kind === 'video').length,
      photo: data.filter((d) => d.kind === 'photo').length,
      draft: data.filter((d) => d.kind === 'draft').length,
    }),
    [data],
  );
  const items = filter === 'all' ? data : data.filter((d) => d.kind === filter);
  const waiting = data.find((d) => d.status === 'preview');
  const thumbH = (item: LibraryItem) => Math.round(cardW * (item.kind === 'photo' ? PHOTO_ASPECT : TEMPLATE_ASPECT));

  const openItem = (item: LibraryItem) => {
    if ((item.status === 'making' || item.status === 'failed') && item.giftId) router.push({ pathname: '/create/making', params: { giftId: item.giftId } });
    else if (item.giftId) router.push({ pathname: '/create/preview', params: { giftId: item.giftId } });
    else if (item.kind === 'draft') router.push('/create/templates');
  };

  return (
    <Screen
      glow="top"
      bottomInset={TAB_BAR_SPACE}
      maxWidth={MAX_WIDE_W}
      contentStyle={{ gap: 18 }}
      scrollProps={{
        ...peekScrollProps,
        refreshControl: <RefreshControl refreshing={isRefetching} onRefresh={() => void refetch()} tintColor={colors.pink} />,
      }}
    >
      <Animated.View entering={enterUp(stagger(0))} style={styles.header}>
        <AppText variant="h1" style={{ flex: 1 }}>
          {t.library.title}
        </AppText>
        <IconButton icon="search" label={t.library.searchLabel} />
        <IconButton icon="filter" label={t.library.sortLabel} />
      </Animated.View>

      <Animated.View entering={enterUp(stagger(1))}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.hRow}>
          <Chip label={t.library.filters.all} count={counts.all} selected={filter === 'all'} onPress={() => setFilter('all')} />
          <Chip label={t.library.filters.video} count={counts.video} selected={filter === 'video'} onPress={() => setFilter('video')} />
          <Chip label={t.library.filters.photo} count={counts.photo} selected={filter === 'photo'} onPress={() => setFilter('photo')} />
          <Chip label={t.library.filters.draft} count={counts.draft} selected={filter === 'draft'} onPress={() => setFilter('draft')} />
        </ScrollView>
      </Animated.View>

      {waiting ? (
        <Animated.View entering={enterUp(stagger(2))} style={{ paddingHorizontal: screenPadding }}>
          <PressableScale onPress={() => openItem(waiting)} style={styles.banner} accessibilityRole="button" accessibilityLabel={t.library.unlockLabel}>
            <Icon name="lock" size={20} color={colors.gold} />
            <View style={{ flex: 1 }}>
              <AppText variant="label">{t.library.waitingTitle}</AppText>
              <AppText variant="caption" color="muted" style={{ fontFamily: fonts.regular, fontSize: 11 }}>
                {t.library.waitingHint}
              </AppText>
            </View>
            <View style={styles.unlock}>
              <AppText variant="label" maxScale={FONT_CAP_TIGHT} style={{ color: colors.goldInk, fontFamily: fonts.bold, fontSize: 12 }}>
                ₹49
              </AppText>
            </View>
          </PressableScale>
        </Animated.View>
      ) : null}

      <View style={{ gap: 12 }}>
        <SectionHeader title={t.library.recent} />
        {isLoading ? (
          <LoadingView minHeight={220} />
        ) : items.length === 0 ? (
          <View style={styles.empty}>
            <Icon name="library" size={32} color={colors.faint} />
            <AppText variant="bodySm" color="muted" align="center">
              {t.library.empty}
            </AppText>
          </View>
        ) : (
          <View style={styles.grid}>
            {items.map((item, i) => (
              <Animated.View key={item.id} entering={enterUp(i * 60)}>
                <LibraryCard
                  item={item}
                  width={cardW}
                  height={thumbH(item)}
                  onPress={() => openItem(item)}
                />
              </Animated.View>
            ))}
          </View>
        )}
      </View>
    </Screen>
  );
}

const GRID_GAP = 12;
const PHOTO_ASPECT = 5 / 4;
const SHADE_TOP = ['rgba(0,0,0,0.45)', 'rgba(0,0,0,0)'] as const;
const SHADE_BOTTOM = ['rgba(0,0,0,0)', 'rgba(0,0,0,0.55)'] as const;

type CardProps = { item: LibraryItem; width: number; height: number; onPress: () => void };

/** One library item: the real poster (a frame of the user's own video). Long-press plays the video once, silently. */
const LibraryCard = memo(({ item, width, height, onPress }: CardProps) => {
  const t = useT();
  const statusLabel = t.library.status[item.status];
  const title = libraryTitle(item);
  const making = item.status === 'making';
  const failed = item.status === 'failed';
  const video = item.kind === 'video' && (item.status === 'hd' || item.status === 'preview') ? item.previewUrl : null;
  const peek = usePeek(item.id, !!video);
  const live = peek.playing;
  const pct = Math.round(item.progress * 100);
  return (
    <View style={{ width }}>
      <PressableScale
        onPress={onPress}
        onLongPress={peek.start}
        delayLongPress={350}
        accessibilityRole="button"
        accessibilityLabel={t.library.cardLabel(title, statusLabel)}
        accessibilityHint={video ? t.components.templateCard.peekHint : undefined}
      >
        <View style={[styles.thumb, { height }]}>
          <PreviewMedia colors={item.colors} posterUri={item.thumbUrl} videoUri={video} playing={live} onEnd={peek.stop} />
          <LinearGradient colors={SHADE_TOP} style={styles.shadeTop} pointerEvents="none" />
          <LinearGradient colors={SHADE_BOTTOM} style={styles.shadeBottom} pointerEvents="none" />
          {making || failed ? <View style={styles.dim} pointerEvents="none" /> : null}
          {item.status === 'preview' && !item.thumbUrl ? (
            <AppText variant="h3" style={styles.watermark}>
              {t.library.watermark}
            </AppText>
          ) : null}

          <View style={styles.center} pointerEvents="none">
            {making ? (
              <View style={styles.stateCard}>
                <BrandLoader size={40} />
                <AppText variant="caption" align="center" maxScale={FONT_CAP_TIGHT}>
                  {t.library.makingVideo}
                </AppText>
              </View>
            ) : failed ? (
              <View style={styles.stateCard}>
                <Icon name="refresh" size={18} color={colors.pinkSoft} />
                <AppText variant="caption" align="center" maxScale={FONT_CAP_TIGHT}>
                  {t.library.tapToRetry}
                </AppText>
              </View>
            ) : !live && item.kind === 'video' ? (
              <View style={styles.play}>
                <PlayGlyph size={16} />
              </View>
            ) : null}
          </View>

          <View style={styles.thumbTop}>
            <View style={{ flexShrink: 1 }}>
              <Badge label={making ? t.library.makingPct(pct) : statusLabel} tone={STATUS_TONE[item.status]} />
            </View>
            <IconButton label={t.library.moreActions} size={28} tone="dark" onPress={() => showActions(item)}>
              <Icon name="more" size={14} />
            </IconButton>
          </View>

          <View style={styles.thumbBottom}>
            {making ? (
              <View style={styles.track}>
                <GradientFill style={{ height: 4, borderRadius: 2, width: `${pct}%` }} />
              </View>
            ) : item.kind === 'photo' ? (
              <View style={styles.glassPill}>
                <Icon name="image" size={11} />
                <AppText variant="micro" maxScale={1.1}>
                  {t.library.photo}
                </AppText>
              </View>
            ) : item.kind === 'video' ? (
              <View style={styles.glassPill}>
                {live ? <View style={styles.liveDot} /> : <Icon name="clock" size={11} />}
                <AppText variant="micro" maxScale={1.1}>
                  0:15
                </AppText>
              </View>
            ) : null}
          </View>
        </View>
      </PressableScale>
      <View style={styles.info}>
        <AppText variant="label" numberOfLines={1} maxScale={FONT_CAP_TIGHT}>
          {title}
        </AppText>
        <AppText variant="caption" color="muted" numberOfLines={1} maxScale={FONT_CAP_TIGHT} style={{ fontSize: 11 }}>
          {librarySubtitle(item)}
        </AppText>
      </View>
    </View>
  );
});
LibraryCard.displayName = 'LibraryCard';

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: screenPadding },
  hRow: { paddingHorizontal: screenPadding, gap: 8 },
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 14,
    borderRadius: radius.lg,
    backgroundColor: 'rgba(255,200,87,0.10)',
    borderWidth: 1,
    borderColor: 'rgba(255,200,87,0.35)',
  },
  unlock: { backgroundColor: colors.gold, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 7 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: GRID_GAP, rowGap: GRID_GAP, paddingHorizontal: screenPadding, alignItems: 'flex-start' },
  thumb: {
    borderRadius: radius.xl,
    overflow: 'hidden',
    padding: 10,
    justifyContent: 'space-between',
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  shadeTop: { position: 'absolute', top: 0, left: 0, right: 0, height: 64 },
  shadeBottom: { position: 'absolute', bottom: 0, left: 0, right: 0, height: 64 },
  dim: { ...StyleSheet.absoluteFill, backgroundColor: 'rgba(10,10,15,0.55)' },
  thumbTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 6 },
  thumbBottom: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  center: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  stateCard: {
    maxWidth: '86%',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm + 2,
    borderRadius: radius.md,
    backgroundColor: 'rgba(10,10,15,0.6)',
    borderWidth: 1,
    borderColor: colors.border,
  },
  watermark: { position: 'absolute', alignSelf: 'center', top: '45%', opacity: 0.2, letterSpacing: 2, transform: [{ rotate: '-25deg' }] },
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
  glassPill: {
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
  track: { flex: 1, height: 4, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.25)', overflow: 'hidden' },
  // Grows with the font size (no fixed height); cards in a row stay top-aligned.
  info: { paddingTop: spacing.sm, paddingBottom: 2, paddingHorizontal: 2 },
  empty: { alignItems: 'center', gap: 10, paddingVertical: 40 },
});
