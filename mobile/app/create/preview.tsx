import { useEffect, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import { LinearGradient } from 'expo-linear-gradient';
import { VideoView } from 'expo-video';
import Animated, {
  Easing,
  cancelAnimation,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withRepeat,
  withTiming,
} from 'react-native-reanimated';
import { usePlayOnce } from '@/hooks/usePlayOnce';
import { useSafeVideoPlayer } from '@/hooks/useSafeVideoPlayer';
import { useGift, useVerifyPayment } from '@/api/hooks';
import type { Gift } from '@/api/types';
import {
  AppText,
  Button,
  GlassCard,
  Icon,
  IconSwap,
  Lottie,
  PauseGlyph,
  PlayGlyph,
  PressableScale,
  Screen,
  TopBar,
  showAlert,
  BrandBars,
  BrandLoader,
} from '@/components';
import { InstagramGlyph, SOCIAL, StoryRing, WhatsAppGlyph } from '@/components/SocialGlyph';
import { useFakePlayback } from '@/hooks/useFakePlayback';
import { brand } from '@/config/brand';
import { env } from '@/config/env';
import { features } from '@/config/features';
import { useT } from '@/i18n';
import { ShareError, prefetchVideo, shareVideo, type ShareTarget, useSocialApps } from '@/share/social';
import { useCreateFlow } from '@/store/createFlow';
import { colors, enterUp, FONT_CAP_TIGHT, fonts, radius, screenPadding, spacing, stagger, useLayout, useMediaSize } from '@/theme';

/**
 * Video card heights (9:16): the card takes the height left over by the rest of the screen, so the pay button (or the
 * share buttons) show without scrolling on normal phones. Big while they decide to pay, smaller once sharing.
 * `fixed` = everything else at normal font size, `text` = the part of it that grows with the font size.
 */
const CARD = {
  pay: { min: 260, max: 405, fixed: 270, text: 188 },
  share: { min: 200, max: 334, fixed: 306, text: 85 },
  making: { min: 240, max: 334, fixed: 200, text: 150 },
} as const;
/** The Instagram / WhatsApp story tiles row (when one of the apps is installed). */
const TILES_H = 140;
/** Round share buttons: widest one gets, gap between them. */
const ROUND_W = 68;
const ROUND_GAP = spacing.lg;

// ---------------------------------------------------------------------------------------------------------------
// Video card

/** The real rendered video (preview or HD) from the server. Plays once (no loop), tap to pause / play, Replay at the end. */
const RealVideo = ({ uri, hd, size }: { uri: string; hd: boolean; size: { w: number; h: number } }) => {
  const t = useT();
  const player = useSafeVideoPlayer(uri, (p) => {
    p.loop = false;
    p.play();
  });
  const { isPlaying, ended, toggle } = usePlayOnce(player);
  return (
    <PressableScale
      onPress={toggle}
      style={[styles.video, { width: size.w, height: size.h }]}
      accessibilityRole="button"
      accessibilityLabel={ended ? t.common.playAgain : isPlaying ? t.preview.pauseVideo : t.preview.playVideo}
    >
      <VideoView player={player} style={StyleSheet.absoluteFill} contentFit="cover" nativeControls={false} />
      {ended ? (
        <View style={styles.play}>
          <Icon name="refresh" size={22} color={colors.text} />
        </View>
      ) : !isPlaying ? (
        <View style={styles.play}>
          <PlayGlyph size={22} />
        </View>
      ) : null}
      {hd ? <HdBadge /> : null}
    </PressableScale>
  );
};

/** Mock mode: gradient + caption standing in for the video. */
const MockVideo = ({ gift, paid, size }: { gift: Gift; paid: boolean; size: { w: number; h: number } }) => {
  const t = useT();
  const playback = useFakePlayback(15);
  return (
    <PressableScale
      onPress={playback.toggle}
      style={[styles.video, { width: size.w, height: size.h }]}
      accessibilityRole="button"
      accessibilityLabel={playback.playing ? t.preview.pauseVideo : t.preview.playVideo}
    >
      <LinearGradient colors={gift.colors} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} />
      <LinearGradient colors={['rgba(0,0,0,0)', 'rgba(0,0,0,0.55)']} start={{ x: 0, y: 0.5 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} />
      <AppText variant="h2" align="center" style={styles.caption}>
        {t.preview.caption[gift.occasion](gift.recipientName)}
      </AppText>
      {!paid ? (
        <AppText variant="h1" style={styles.watermark}>
          {t.preview.watermark}
        </AppText>
      ) : null}
      <View style={styles.play}>
        <IconSwap active={playback.playing} on={<PauseGlyph size={22} />} off={<PlayGlyph size={22} />} />
      </View>
      <View style={styles.track}>
        <View style={[styles.fill, { width: `${playback.progress * 100}%` }]} />
      </View>
      {paid ? <HdBadge /> : null}
    </PressableScale>
  );
};

const HdBadge = () => (
  <View style={styles.hdBadge}>
    <AppText variant="micro" style={{ color: colors.successInk }}>
      HD
    </AppText>
  </View>
);

// ---------------------------------------------------------------------------------------------------------------
// Share pieces

/** Big tile: post the video as an Instagram story / WhatsApp status. */
const StoryTile = ({
  kind,
  title,
  hint,
  busy,
  disabled,
  onPress,
}: {
  kind: 'instagram' | 'whatsapp';
  title: string;
  hint: string;
  busy: boolean;
  disabled: boolean;
  onPress: () => void;
}) => (
  <PressableScale
    onPress={onPress}
    disabled={disabled}
    haptic="light"
    style={[styles.tile, { borderColor: kind === 'instagram' ? 'rgba(214,41,118,0.45)' : 'rgba(37,211,102,0.4)' }]}
    accessibilityRole="button"
    accessibilityLabel={`${title}. ${hint}`}
  >
    <LinearGradient
      colors={kind === 'instagram' ? ['rgba(214,41,118,0.22)', 'rgba(79,91,213,0.10)'] : ['rgba(37,211,102,0.20)', 'rgba(37,211,102,0.05)']}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={StyleSheet.absoluteFill}
    />
    <View style={styles.tileRing}>
      <StoryRing kind={kind} size={50} />
      <View style={styles.tileGlyph}>
        {busy ? (
          <BrandBars color={colors.text} height={18} />
        ) : kind === 'instagram' ? (
          <InstagramGlyph size={22} color={colors.text} />
        ) : (
          <WhatsAppGlyph size={22} color={colors.text} />
        )}
      </View>
    </View>
    <View style={{ gap: 2 }}>
      <AppText variant="label" numberOfLines={2} maxScale={FONT_CAP_TIGHT} style={{ fontSize: 14 }}>
        {title}
      </AppText>
      <AppText variant="caption" color="muted" numberOfLines={2} maxScale={FONT_CAP_TIGHT}>
        {hint}
      </AppText>
    </View>
  </PressableScale>
);

/** Small round button in the "Or send it" row. */
const RoundAction = ({
  label,
  tint,
  glyph,
  busy,
  disabled,
  onPress,
  width,
}: {
  width: number;
  label: string;
  tint: string;
  glyph: React.ReactNode;
  busy: boolean;
  disabled: boolean;
  onPress: () => void;
}) => (
  <PressableScale onPress={onPress} disabled={disabled} style={[styles.round, { width }]} accessibilityRole="button" accessibilityLabel={label}>
    <View style={[styles.roundIcon, { backgroundColor: `${tint}1F`, borderColor: `${tint}55` }]}>
      {busy ? <BrandBars color={tint} height={18} /> : glyph}
    </View>
    <AppText variant="caption" color="textSecondary" numberOfLines={1} maxScale={1.1} adjustsFontSizeToFit minimumFontScale={0.8}>
      {label}
    </AppText>
  </PressableScale>
);

/** Thin bar that sweeps while the HD video renders. Still when Reduce Motion is on. */
const SweepBar = () => {
  const reduce = useReducedMotion();
  const x = useSharedValue(0);
  useEffect(() => {
    if (reduce) return;
    x.value = withRepeat(withTiming(1, { duration: 1400, easing: Easing.inOut(Easing.quad) }), -1, false);
    return () => cancelAnimation(x);
  }, [reduce, x]);
  const style = useAnimatedStyle(() => ({ left: `${-40 + x.value * 140}%` }));
  return (
    <View style={styles.sweepTrack}>
      {reduce ? (
        <View style={[styles.sweep, { left: '30%' }]} />
      ) : (
        <Animated.View style={[styles.sweep, style]}>
          <LinearGradient colors={['#FF4D8D', '#C04CF0', '#7C5CFF']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={StyleSheet.absoluteFill} />
        </Animated.View>
      )}
    </View>
  );
};

const Tick = ({ text }: { text: string }) => (
  <View style={styles.tickRow}>
    <View style={styles.tick}>
      <Icon name="check" size={12} color={colors.successInk} />
    </View>
    <AppText variant="bodySm" color="textSecondary" style={{ flex: 1 }}>
      {text}
    </AppText>
  </View>
);

// ---------------------------------------------------------------------------------------------------------------

export default function Preview() {
  const t = useT();
  const { giftId } = useLocalSearchParams<{ giftId: string }>();
  const { data: gift } = useGift(giftId);
  const verify = useVerifyPayment();
  const apps = useSocialApps();
  const [busy, setBusy] = useState<ShareTarget | null>(null);
  const [burstDone, setBurstDone] = useState(false);

  const paid = gift?.status === 'paid';
  const hdReady = paid && Boolean(gift?.hdUrl);
  const videoUrl = hdReady ? gift?.hdUrl : gift?.previewUrl;
  const realVideo = videoUrl?.startsWith('http') ? videoUrl : null; // mock uses mock:// placeholders

  // Free app (features.freeForAll): no pay screen. A ready preview is unlocked automatically, once per gift; the screen
  // shows "Making HD" meanwhile, and a Try again card if the unlock fails.
  const autoUnlock = features.freeForAll && gift?.status === 'preview_ready';
  const unlockedFor = useRef<string | null>(null);
  const unlock = verify.mutate;
  useEffect(() => {
    if (!autoUnlock || !giftId || unlockedFor.current === giftId) return;
    unlockedFor.current = giftId;
    unlock(giftId);
  }, [autoUnlock, giftId, unlock]);
  const unlockFailed = autoUnlock && verify.isError;
  const unlocking = autoUnlock && !verify.isError;

  const making = (paid && !hdReady && Boolean(realVideo)) || unlocking;
  const sharing = paid && !making;
  const tiles = (apps.instagram ? 1 : 0) + (apps.whatsapp ? 1 : 0);

  const { textScale, contentWidth } = useLayout();
  const plan = making || unlockFailed ? CARD.making : sharing ? CARD.share : CARD.pay;
  const tilesSpace = sharing && apps.checked && tiles > 0 ? TILES_H * textScale : 0;
  const media = useMediaSize({ aspect: 9 / 16, reserve: plan.fixed + plan.text * textScale + tilesSpace, minHeight: plan.min, maxHeight: plan.max });
  // Four round buttons always fit one row (narrow phones): each at most 68 wide.
  const roundW = Math.min(ROUND_W, Math.floor((contentWidth - screenPadding * 2 - ROUND_GAP * 3) / 4));

  // Fetch the HD file as soon as the share buttons show, so the first tap opens the app at once.
  useEffect(() => {
    if (gift && hdReady) prefetchVideo(gift.id, gift.hdUrl);
  }, [gift, hdReady]);

  if (!gift) {
    return (
      <View style={styles.loading}>
        <BrandLoader size={72} />
      </View>
    );
  }

  const name = gift.recipientName;
  const caption = t.preview.caption[gift.occasion](name).replace('\n', ' ');
  const message = gift.forSelf ? t.preview.shareSelf(caption, brand.name) : t.preview.shareFor(caption, gift.senderName);

  const share = async (target: ShareTarget) => {
    if (busy) return;
    setBusy(target);
    try {
      const result = await shareVideo({ target, giftId: gift.id, videoUrl: hdReady ? gift.hdUrl : null, message, apps });
      if (result === 'saved') showAlert(t.preview.savedTitle, t.preview.savedBody, undefined, { tone: 'success' });
    } catch (e) {
      const err = e instanceof ShareError ? e : new ShareError(t.preview.couldNotShare, t.common.pleaseTryAgain);
      showAlert(err.title, err.message, undefined, { tone: 'error' });
    } finally {
      setBusy(null);
    }
  };

  // A scratch-card voucher lowers the price (the server picks the best one and uses it at payment).
  const offer = gift.offer ?? null;
  const price = offer ? offer.price : gift.price;
  const free = price === 0;
  /** Mock of Google Play Billing: launch purchase → server verifies token → HD unlocked. A free template skips the purchase. */
  const pay = async () => {
    try {
      await verify.mutateAsync(gift.id);
    } catch {
      showAlert(free ? t.preview.couldNotUnlock : t.preview.paymentFailed, free ? t.common.pleaseTryAgain : t.preview.notCharged, undefined, { tone: 'error' });
    }
  };

  const finish = () => {
    useCreateFlow.getState().reset();
    router.dismissTo('/(tabs)/library');
  };

  const size = { w: media.width, h: media.height };
  const storyHint = env.facebookAppId ? t.preview.storyDirect : t.preview.storyPick;

  return (
    <Screen glow="center" contentStyle={{ gap: spacing.xl }} bottomInset={24}>
      <TopBar title={sharing ? t.preview.titleReady : making ? t.preview.titleMakingHd : t.preview.titlePreview} step={4} onBack={finish} />

      {/* Video + animation layer */}
      <View style={[styles.stage, { height: size.h }]}>
        {!paid && !making && !unlockFailed ? (
          <View pointerEvents="none" style={[styles.halo, { top: (size.h - 440) / 2 }, { transform: [{ scale: size.h / CARD.pay.max }] }]}>
            <Lottie name="halo" style={StyleSheet.absoluteFill} />
          </View>
        ) : null}
        <Animated.View entering={enterUp(stagger(0))} style={[styles.videoShadow, sharing && styles.videoShadowDone]}>
          {realVideo ? (
            <RealVideo key={realVideo} uri={realVideo} hd={hdReady} size={size} />
          ) : (
            <MockVideo gift={gift} paid={paid} size={size} />
          )}
        </Animated.View>
        {sharing && !burstDone ? (
          <View pointerEvents="none" style={[styles.burst, { top: (size.h - 360) / 2 }]}>
            <Lottie name="success" loop={false} style={StyleSheet.absoluteFill} onFinish={() => setBurstDone(true)} />
          </View>
        ) : null}
      </View>

      <View style={{ paddingHorizontal: screenPadding }}>
        {unlockFailed ? (
          <Animated.View key="unlockFailed" entering={enterUp(0)} style={{ gap: spacing.lg }}>
            <GlassCard padding={spacing.lg} rounded={radius.xl} style={{ gap: 4 }}>
              <AppText variant="title">{t.preview.couldNotUnlock}</AppText>
              <AppText variant="bodySm" color="muted">
                {t.preview.checkAndRetry}
              </AppText>
            </GlassCard>
            <Button label={t.common.tryAgain} onPress={() => verify.mutate(gift.id)} />
            <Button label={t.preview.goToLibrary} variant="glass" onPress={finish} />
          </Animated.View>
        ) : making ? (
          <Animated.View key="making" entering={enterUp(0)} style={{ gap: spacing.lg }}>
            <GlassCard padding={spacing.lg} rounded={radius.xl} style={{ gap: spacing.md }}>
              <View style={styles.makingHead}>
                <View style={styles.eq}>
                  <BrandLoader size={34} />
                </View>
                <View style={{ flex: 1, gap: 2 }}>
                  <AppText variant="title">{features.freeForAll ? t.preview.almostThere : t.preview.paymentDone}</AppText>
                  <AppText variant="bodySm" color="muted">
                    {t.preview.makingHdBody}
                  </AppText>
                </View>
              </View>
              <SweepBar />
              <AppText variant="caption" color="faint">
                {t.preview.leaveScreen}
              </AppText>
            </GlassCard>
            <Button label={t.preview.goToLibrary} variant="glass" onPress={finish} />
          </Animated.View>
        ) : sharing ? (
          <View key="share" style={{ gap: spacing.lg }}>
            <Animated.View entering={enterUp(stagger(1))} style={{ gap: 4 }}>
              <AppText variant="h2" align="center">
                {gift.forSelf ? t.preview.yourVideoReady : t.preview.sendTo(name)}
              </AppText>
              <AppText variant="bodySm" color="muted" align="center">
                {t.preview.shareSub}
              </AppText>
            </Animated.View>

            {apps.checked && tiles > 0 ? (
              <Animated.View entering={enterUp(stagger(2))} style={styles.tiles}>
                {apps.instagram ? (
                  <StoryTile
                    kind="instagram"
                    title={t.preview.igStory}
                    hint={storyHint}
                    busy={busy === 'igStory'}
                    disabled={busy !== null}
                    onPress={() => void share('igStory')}
                  />
                ) : null}
                {apps.whatsapp ? (
                  <StoryTile
                    kind="whatsapp"
                    title={t.preview.waStatus}
                    hint={t.preview.waStatusHint}
                    busy={busy === 'waStatus'}
                    disabled={busy !== null}
                    onPress={() => void share('waStatus')}
                  />
                ) : null}
              </Animated.View>
            ) : null}

            <Animated.View entering={enterUp(stagger(3))} style={{ gap: spacing.md }}>
              {tiles > 0 ? (
                <AppText variant="caption" color="faint" align="center">
                  {t.preview.orSendIt}
                </AppText>
              ) : null}
              <View style={styles.roundRow}>
                {apps.whatsapp ? (
                  <RoundAction
                    width={roundW}
                    label="WhatsApp"
                    tint={SOCIAL.whatsapp}
                    glyph={<WhatsAppGlyph color={SOCIAL.whatsapp} />}
                    busy={busy === 'whatsapp'}
                    disabled={busy !== null}
                    onPress={() => void share('whatsapp')}
                  />
                ) : null}
                {apps.instagram ? (
                  <RoundAction
                    width={roundW}
                    label="Instagram"
                    tint={SOCIAL.instagram}
                    glyph={<InstagramGlyph color={SOCIAL.instagram} />}
                    busy={busy === 'instagram'}
                    disabled={busy !== null}
                    onPress={() => void share('instagram')}
                  />
                ) : null}
                <RoundAction
                  width={roundW}
                  label={t.preview.save}
                  tint={colors.violet}
                  glyph={<Icon name="download" size={22} color={colors.violet} />}
                  busy={busy === 'save'}
                  disabled={busy !== null}
                  onPress={() => void share('save')}
                />
                <RoundAction
                  width={roundW}
                  label={t.preview.more}
                  tint={colors.gold}
                  glyph={<Icon name="share" size={22} color={colors.gold} />}
                  busy={busy === 'more'}
                  disabled={busy !== null}
                  onPress={() => void share('more')}
                />
              </View>
            </Animated.View>

            <Animated.View entering={enterUp(stagger(4))}>
              <Button label={t.common.done} variant="glass" onPress={finish} />
            </Animated.View>
          </View>
        ) : (
          <View key="pay" style={{ gap: spacing.lg }}>
            <Animated.View entering={enterUp(stagger(1))}>
              <AppText variant="h2" align="center">
                {gift.forSelf ? t.preview.hereYourSong : t.preview.hereNameSong(name)}
              </AppText>
            </Animated.View>
            <Animated.View entering={enterUp(stagger(2))}>
              <GlassCard padding={spacing.lg} rounded={radius.xl} style={{ gap: spacing.md }}>
                <View style={styles.priceHead}>
                  <View style={{ flex: 1, gap: 4 }}>
                    <AppText variant="title">{t.preview.hdVideo}</AppText>
                    {offer ? (
                      <View style={styles.voucher}>
                        <Icon name="sparkle" size={11} color={colors.success} strokeWidth={2.4} />
                        <AppText variant="micro" style={{ color: colors.success, flexShrink: 1 }}>
                          {t.preview.voucherApplied(offer.label)}
                        </AppText>
                      </View>
                    ) : null}
                  </View>
                </View>
                <View style={styles.divider} />
                <Tick text={t.preview.tickNoWatermark} />
                <Tick text={t.preview.tickPost} />
                <Tick text={t.preview.tickKeep} />
              </GlassCard>
            </Animated.View>
            <Animated.View entering={enterUp(stagger(3))}>
              <Button label={t.common.continue} loading={verify.isPending} onPress={pay} />
            </Animated.View>
          </View>
        )}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
  stage: { alignItems: 'center', justifyContent: 'center' },
  halo: { position: 'absolute', width: 320, height: 440, alignSelf: 'center' },
  burst: { position: 'absolute', width: 360, height: 360, alignSelf: 'center' },
  videoShadow: { borderRadius: radius.xxl, shadowColor: colors.magenta, shadowOpacity: 0.45, shadowRadius: 32, shadowOffset: { width: 0, height: 18 }, elevation: 14 },
  videoShadowDone: { shadowColor: colors.success, shadowOpacity: 0.3 },
  video: { borderRadius: radius.xxl, overflow: 'hidden', alignItems: 'center', borderWidth: 1, borderColor: colors.borderStrong },
  caption: { marginTop: 36, fontFamily: fonts.extrabold, fontSize: 24, lineHeight: 28 },
  watermark: { position: 'absolute', top: '62%', opacity: 0.18, letterSpacing: 4, transform: [{ rotate: '-25deg' }] },
  play: {
    position: 'absolute',
    top: '45%',
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: 'rgba(255,255,255,0.25)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.4)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingLeft: 3,
  },
  track: { position: 'absolute', left: 16, right: 16, bottom: 22, height: 3, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.3)' },
  fill: { height: 3, borderRadius: 2, backgroundColor: colors.text },
  hdBadge: { position: 'absolute', top: 12, right: 12, backgroundColor: colors.success, borderRadius: 7, paddingHorizontal: 7, paddingVertical: 3 },

  tiles: { flexDirection: 'row', gap: spacing.md },
  tile: {
    flex: 1,
    minHeight: 124,
    borderRadius: radius.xl,
    borderWidth: 1,
    padding: spacing.md + 2,
    gap: spacing.md,
    overflow: 'hidden',
    backgroundColor: colors.glassSoft,
  },
  tileRing: { width: 50, height: 50 },
  tileGlyph: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' },

  roundRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: ROUND_GAP },
  round: { alignItems: 'center', gap: 6 },
  roundIcon: { width: 56, height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center', borderWidth: 1 },

  makingHead: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  eq: { width: 48, height: 48, borderRadius: radius.lg, backgroundColor: colors.glassStrong, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' },
  sweepTrack: { height: 4, borderRadius: 2, backgroundColor: colors.glassStrong, overflow: 'hidden' },
  sweep: { position: 'absolute', top: 0, bottom: 0, width: '40%', borderRadius: 2, overflow: 'hidden', backgroundColor: colors.magenta },

  priceHead: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  voucher: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  divider: { height: 1, backgroundColor: colors.border },
  tickRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm + 2 },
  tick: { width: 18, height: 18, borderRadius: 9, backgroundColor: colors.success, alignItems: 'center', justifyContent: 'center' },
});

