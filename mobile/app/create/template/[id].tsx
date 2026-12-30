import { useState } from 'react';
import { ScrollView, Share, StyleSheet, View } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import * as Clipboard from 'expo-clipboard';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Animated from 'react-native-reanimated';
import { useTemplate } from '@/api/hooks';
import { AppText, Badge, Button, CreditPill, Icon, IconButton, type IconName, IconSwap, PlayGlyph, PressableScale, BrandLoader } from '@/components';
import { useT } from '@/i18n';
import { useCreateFlow } from '@/store/createFlow';
import { colors, enterUp, FONT_CAP_TIGHT, MAX_CONTENT_W, radius, screenPadding, stagger, useLayout, useMediaSize } from '@/theme';

/** Room under the scroll content for the Continue footer before it is measured (button 56 + fade + padding). */
const FOOTER_SPACE = 112;
/** Height of everything but the card at normal font size (top bar, title, ID, facts, description, footer)… */
const RESERVE_FIXED = 291;
/** …and the part of it that grows with the font size. */
const RESERVE_TEXT = 132;

export default function TemplatePreview() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const tr = useT();
  const c = tr.create;
  const insets = useSafeAreaInsets();
  const { textScale, isNarrow, isLargeText } = useLayout();
  // The 9:16 card takes the height that is left, so name, facts and Continue fit on one screen on normal phones.
  const card = useMediaSize({ aspect: 9 / 16, reserve: RESERVE_FIXED + RESERVE_TEXT * textScale, minHeight: 300, maxHeight: 533 });
  const [footerH, setFooterH] = useState(FOOTER_SPACE);
  // Narrow phone or big font size: the four facts sit 2 × 2 instead of in one squeezed row.
  const factsGrid = isNarrow || isLargeText;
  const { data: t, isLoading } = useTemplate(id);
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);

  if (isLoading || !t) {
    return (
      <View style={styles.loading}>
        <BrandLoader size={72} />
      </View>
    );
  }

  // The preview is a 9:16 video: show it whole as a card, not cropped into a wide hero.
  const cardW = card.width;
  const cardH = card.height;

  const facts: { icon: IconName; value: string; label: string }[] = [
    { icon: 'clock', value: c.seconds(t.durationSec), label: c.length },
    { icon: 'image', value: `${t.photosMin}–${t.photosMax}`, label: c.photos },
    { icon: 'music', value: t.songMode === 'upload' ? c.yourSong : t.songMode === 'none' ? c.noMusic : t.songMode === 'fixed' ? c.templateSong : c.aiSong, label: c.music },
    { icon: 'film', value: '1080p', label: c.quality },
  ];

  const copyId = async () => {
    await Clipboard.setStringAsync(t.id);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const openPreview = () => router.push({ pathname: '/create/watch', params: { id: t.id } });

  const useTemplateNow = () => {
    const flow = useCreateFlow.getState();
    if (flow.templateId && flow.templateId !== t.id) flow.reset(); // another template = a new gift, so a new song
    useCreateFlow.getState().set({ templateId: t.id, occasion: t.occasion });
    router.push('/create/details');
  };

  return (
    <View style={styles.root}>
      {/* Soft wash in the template's colour behind the card */}
      <LinearGradient colors={[t.colors[0], colors.bg]} locations={[0, 1]} style={[styles.glow, { height: insets.top + cardH + 120 }]} pointerEvents="none" />

      <ScrollView
        showsVerticalScrollIndicator={false}
        contentContainerStyle={[styles.column, { paddingTop: insets.top + 12, paddingBottom: footerH + 8 }]}
      >
        <View style={styles.topBar}>
          <IconButton icon="back" label={tr.common.goBack} size={40} tone="dark" onPress={() => router.back()} />
          <CreditPill />
          <View style={{ flexDirection: 'row', gap: 8 }}>
            <IconButton label={saved ? c.removeSaved : c.saveTemplate} size={40} tone="dark" onPress={() => setSaved((s) => !s)}>
              <IconSwap active={saved} on={<Icon name="heart" size={20} color={colors.pink} strokeWidth={2.4} />} off={<Icon name="heart" size={20} />} />
            </IconButton>
            <IconButton icon="share" label={c.shareTemplate} size={40} tone="dark" onPress={() => void Share.share({ message: c.shareMessage(t.name, t.id) })} />
          </View>
        </View>

        {/* 9:16 preview card: tap opens the real preview video full screen (create/watch) */}
        <Animated.View entering={enterUp(stagger(0))} style={styles.cardWrap}>
          <PressableScale
            onPress={openPreview}
            style={[styles.card, { width: cardW, height: cardH }]}
            accessibilityRole="button"
            accessibilityLabel={c.watchPreview}
          >
            <LinearGradient colors={t.colors} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} />
            {t.thumbUrl ? <Image source={{ uri: t.thumbUrl }} contentFit="cover" style={StyleSheet.absoluteFill} accessibilityIgnoresInvertColors /> : null}
            <LinearGradient
              colors={['rgba(0,0,0,0.25)', 'rgba(0,0,0,0)', 'rgba(0,0,0,0)', 'rgba(0,0,0,0.55)']}
              locations={[0, 0.22, 0.72, 1]}
              style={StyleSheet.absoluteFill}
            />
            {t.tags[0] ? (
              <View style={styles.cardTag}>
                <Badge label={t.tags[0].toUpperCase()} tone="brand" />
              </View>
            ) : null}
            {/* No made-up greeting on top: the card only shows the template's own poster (its real text and look). */}
            <View style={styles.play}>
              <PlayGlyph size={22} />
            </View>
            <View style={styles.cardBottom}>
              <View style={styles.pill}>
                <Icon name="volume" size={14} />
                <AppText variant="caption" maxScale={1.1} numberOfLines={1} style={{ fontSize: 11, flexShrink: 1 }}>
                  {c.tapForSound}
                </AppText>
              </View>
              <View style={[styles.pill, { flexShrink: 0 }]}>
                <AppText variant="micro" maxScale={1.1}>{`0:${String(t.durationSec).padStart(2, '0')}`}</AppText>
              </View>
            </View>
          </PressableScale>
        </Animated.View>

        {/* Info */}
        <View style={styles.info}>
          <Animated.View entering={enterUp(stagger(1))} style={{ alignItems: 'center', gap: 10 }}>
            <AppText variant="h1" align="center" numberOfLines={2} style={{ fontSize: 26, lineHeight: 32 }}>
              {t.name}
            </AppText>
            <View style={styles.metaRow}>
              <PressableScale onPress={copyId} style={styles.idPill} accessibilityRole="button" accessibilityLabel={c.copyId(t.id)}>
                <AppText variant="micro" color="muted">
                  {c.idLabel}
                </AppText>
                <AppText variant="label" maxScale={FONT_CAP_TIGHT} style={{ fontSize: 12, letterSpacing: 0.5 }}>
                  {t.id}
                </AppText>
                <Icon name={copied ? 'check' : 'copy'} size={14} color={copied ? colors.success : colors.muted} />
              </PressableScale>
            </View>
          </Animated.View>
          <Animated.View entering={enterUp(stagger(2))} style={[styles.facts, factsGrid && styles.factsGrid]}>
            {facts.map((f, i) => (
              <View key={f.label} style={[styles.factWrap, factsGrid && styles.factWrapGrid]}>
                <View style={styles.fact}>
                  <Icon name={f.icon} size={18} color={colors.pinkSoft} />
                  <AppText variant="label" align="center" maxScale={FONT_CAP_TIGHT}>
                    {f.value}
                  </AppText>
                  <AppText variant="micro" color="muted" align="center" style={{ letterSpacing: 0 }}>
                    {f.label}
                  </AppText>
                </View>
                {i < facts.length - 1 && !factsGrid ? <View style={styles.divider} /> : null}
              </View>
            ))}
          </Animated.View>
          {t.description ? (
            <Animated.View entering={enterUp(stagger(3))}>
              <AppText variant="bodySm" color="muted" align="center" numberOfLines={2} style={{ lineHeight: 20 }}>
                {t.description}
              </AppText>
            </Animated.View>
          ) : null}
        </View>
      </ScrollView>

      {/* Continue only: the price is shown later, on the preview & pay screen */}
      <LinearGradient
        colors={['rgba(10,10,15,0)', colors.bg, colors.bg]}
        locations={[0, 0.35, 1]}
        style={[styles.footer, { paddingBottom: Math.max(insets.bottom, 12) + 10 }]}
        onLayout={(e) => setFooterH(Math.round(e.nativeEvent.layout.height))}
      >
        <View style={styles.footerInner}>
          <Button label={tr.common.continue} onPress={useTemplateNow} />
        </View>
      </LinearGradient>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  // Tablets / open foldables: one centred column.
  column: { width: '100%', maxWidth: MAX_CONTENT_W, alignSelf: 'center' },
  loading: { flex: 1, backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
  glow: { position: 'absolute', top: 0, left: 0, right: 0, opacity: 0.22 },
  topBar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: screenPadding },
  cardWrap: { alignItems: 'center', marginTop: 16 },
  card: {
    borderRadius: radius.xxl,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.18)',
    alignItems: 'center',
    justifyContent: 'center',
    elevation: 12,
  },
  cardTag: { position: 'absolute', top: 12, left: 12 },
  play: {
    width: 64,
    height: 64,
    borderRadius: 32,
    backgroundColor: 'rgba(255,255,255,0.22)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.4)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingLeft: 3,
  },
  cardBottom: { position: 'absolute', bottom: 12, left: 12, right: 12, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  pill: { flexShrink: 1, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: 'rgba(0,0,0,0.35)', borderRadius: 10, paddingHorizontal: 10, paddingVertical: 6 },
  info: { paddingHorizontal: screenPadding, gap: 16, marginTop: 20 },
  metaRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  idPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 10,
    backgroundColor: colors.glassSoft,
    borderWidth: 1,
    borderColor: colors.border,
  },
  facts: { flexDirection: 'row', paddingVertical: 12, borderRadius: radius.lg, backgroundColor: colors.glassSoft, borderWidth: 1, borderColor: colors.border },
  factWrap: { flex: 1, flexDirection: 'row', alignItems: 'center' },
  factsGrid: { flexWrap: 'wrap', rowGap: 12 },
  factWrapGrid: { flex: 0, width: '50%' },
  fact: { flex: 1, alignItems: 'center', gap: 3, paddingHorizontal: 4 },
  divider: { width: 1, height: 40, backgroundColor: 'rgba(255,255,255,0.08)' },
  footer: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingTop: 32, paddingHorizontal: screenPadding },
  footerInner: { width: '100%', maxWidth: MAX_CONTENT_W - screenPadding * 2, alignSelf: 'center' },
});
