import { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, BackHandler, StyleSheet, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import * as Haptics from 'expo-haptics';
import Animated, { Easing, ReduceMotion, useAnimatedStyle, useSharedValue, withDelay, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useBilling, useTemplates } from '@/api/hooks';
import type { Billing, Template } from '@/api/types';
import { offerTexts, videosFor } from '@/billing/texts';
import { usePlanPurchase } from '@/billing/usePlanPurchase';
import {
  AppText, BrandLoader, Button, firstCharge, FitPage, GlassCard, GradientFill, Icon, IconButton, LoadingView, Lottie, OfferCard, PaidLabel, PressableScale, PreviewMedia, Screen,
  SUCCESS, SuccessArt, useCountUp, useSuccessClock,
  type IconName, type LottieName,
} from '@/components';
import { env } from '@/config/env';
import { useAppLanguage, useT } from '@/i18n';
import { useAuthStore } from '@/store/auth';
import { colors, enterUp, fonts, FONT_CAP_TIGHT, gradients, radius, screenPadding, spacing, stagger } from '@/theme';
import { dayMonth } from '@/utils/format';
import { openSupport } from '@/utils/support';

const close = () => (router.canGoBack() ? router.back() : router.replace('/(tabs)'));
const seePlan = () => router.replace('/credits');

// ─────────────────────────────────────────── small parts
const Link = ({ label, onPress, tone = 'pinkSoft' }: { label: string; onPress: () => void; tone?: 'pinkSoft' | 'muted' }) => (
  <PressableScale onPress={onPress} accessibilityRole="button" style={styles.link}>
    <AppText variant={tone === 'muted' ? 'caption' : 'label'} color={tone}>
      {label}
    </AppText>
  </PressableScale>
);

const TopRow = ({ credits, onClose }: { credits?: number; onClose?: () => void }) => {
  const t = useT();
  return (
    <View style={styles.top}>
      {onClose ? <IconButton icon="close" label={t.common.close} size={40} onPress={onClose} /> : <View style={{ height: 40 }} />}
      {credits === undefined ? null : (
        <View style={styles.balance}>
          <Icon name="bolt" size={15} color={colors.gold} strokeWidth={2.2} />
          <AppText variant="label" maxScale={FONT_CAP_TIGHT} style={{ color: colors.gold }}>
            {t.billing.credits(credits)}
          </AppText>
        </View>
      )}
    </View>
  );
};

/** Three real template covers, one per occasion, the first in front. Still pictures: no video traffic. */
const Posters = ({ height, boxHeight }: { height: number; boxHeight: number }) => {
  const { data } = useTemplates();
  const picks: Template[] = [];
  for (const tpl of data ?? []) {
    if (tpl.thumbUrl && picks.length < 3 && !picks.some((p) => p.occasion === tpl.occasion)) picks.push(tpl);
  }
  for (const tpl of data ?? []) if (tpl.thumbUrl && picks.length < 3 && !picks.includes(tpl)) picks.push(tpl);
  const card = (n: number, scale: number, style: object) => {
    const h = height * scale;
    return (
      <View style={[styles.poster, { height: h, width: (h * 9) / 16 }, style]}>
        <PreviewMedia colors={picks[n]?.colors ?? [gradients.brand[0], gradients.brand[2]]} posterUri={picks[n]?.thumbUrl} />
      </View>
    );
  };
  const side = height * 0.47;
  return (
    <View style={[styles.posters, { height: boxHeight }]} pointerEvents="none" importantForAccessibility="no-hide-descendants">
      {card(1, 0.8, { transform: [{ translateX: -side }, { rotate: '-8deg' }], opacity: 0.85 })}
      {card(2, 0.8, { transform: [{ translateX: side }, { rotate: '8deg' }], opacity: 0.85 })}
      {card(0, 1, {})}
      {/* The covers melt into the background, and the background glow comes back softly under them. */}
      <LinearGradient colors={['rgba(10,10,15,0)', colors.bg]} style={[styles.fade, { height: boxHeight * 0.45 }]} />
      <LinearGradient colors={[colors.bg, 'rgba(10,10,15,0)']} style={[styles.fade, { bottom: -140, height: 140 }]} />
    </View>
  );
};

const Facts = ({ rows }: { rows: [label: string, value: string, gold?: boolean][] }) => (
  <GlassCard padding={0} rounded={radius.xxl} style={{ paddingHorizontal: spacing.lg }}>
    {rows.map(([label, value, gold], n) => (
      <View key={label} style={[styles.fact, n > 0 && styles.factLine]}>
        <AppText variant="bodySm" color="muted" style={{ flexShrink: 1 }}>
          {label}
        </AppText>
        <AppText variant="label" style={[styles.factValue, gold ? { color: colors.gold } : null]}>
          {value}
        </AppText>
      </View>
    ))}
  </GlassCard>
);

const Steps = ({ rows }: { rows: { icon: IconName; title: string; body: string }[] }) => (
  <GlassCard rounded={radius.xxl} style={{ gap: spacing.lg }}>
    {rows.map((r) => (
      <View key={r.title} style={styles.stepRow}>
        <View style={styles.stepIcon}>
          <Icon name={r.icon} size={18} />
        </View>
        <View style={{ flex: 1, gap: 1 }}>
          <AppText variant="label" style={{ fontSize: 14 }}>
            {r.title}
          </AppText>
          <AppText variant="caption" color="muted">
            {r.body}
          </AppText>
        </View>
      </View>
    ))}
  </GlassCard>
);

// ─────────────────────────────────────────── the offer
const Offer = ({ billing, onBuy, busy }: { billing: Billing; onBuy: () => void; busy: boolean }) => {
  const tr = useT();
  const t = tr.billing;
  const lang = useAppLanguage();
  const insets = useSafeAreaInsets();
  const p = billing.prices;
  const trial = billing.trialAvailable;
  const words = offerTexts(p, lang, trial);
  const footer = (
    <View style={[styles.sheet, { paddingBottom: Math.max(insets.bottom, spacing.sm) }]}>
      <AppText variant="caption" color="textSecondary" align="center">
        {trial ? t.trialTerms(p.trialInr, p.monthlyInr, firstCharge(p, true)) : t.monthlyTerms(p.monthlyInr)}
      </AppText>
      <Button label={trial ? t.startTrial(p.trialInr) : t.startMonthly(p.monthlyInr)} loading={busy} onPress={onBuy} />
      <View style={styles.legal}>
        <Link tone="muted" label={tr.profile.terms} onPress={() => router.push('/terms')} />
        <Link tone="muted" label={tr.profile.refunds} onPress={() => router.push('/refunds')} />
      </View>
    </View>
  );
  return (
    <FitPage
      minHero={[170, 110, 48]}
      footer={footer}
      hero={(h) => (
        <>
          {h >= 90 ? <Posters height={Math.min(h, 340)} boxHeight={h} /> : null}
          <View style={StyleSheet.absoluteFill} pointerEvents="box-none">
            <TopRow credits={billing.credits} onClose={busy ? undefined : close} />
          </View>
        </>
      )}
    >
      {(density) => (
        <View style={{ gap: [spacing.lg, spacing.md, spacing.sm][density], paddingBottom: [spacing.lg, spacing.md, spacing.sm][density] }}>
          <Animated.View entering={enterUp(stagger(0))} style={styles.words}>
            {words.badge ? (
              <GradientFill style={styles.badge}>
                <AppText variant="overline" maxScale={FONT_CAP_TIGHT}>
                  {words.badge}
                </AppText>
              </GradientFill>
            ) : null}
            <AppText align="center" maxScale={FONT_CAP_TIGHT} accessibilityRole="header" style={[styles.title, TITLE_SIZE[density]]}>
              {words.title}
            </AppText>
            <AppText variant="bodySm" color="muted" align="center">
              {billing.freeVideo ? t.freeStill : words.subtitle}
            </AppText>
          </Animated.View>
          <Animated.View entering={enterUp(stagger(1))} style={styles.pad}>
            <OfferCard billing={billing} density={density} />
          </Animated.View>
          <Animated.View entering={enterUp(stagger(2))} style={[styles.pad, { gap: density === 0 ? 7 : 3 }]}>
            {words.benefits.map((b) => (
              <View key={b} style={styles.benefit}>
                <View style={styles.tick}>
                  <Icon name="check" size={11} color={colors.success} strokeWidth={3} />
                </View>
                <AppText variant={density === 2 ? 'caption' : 'bodySm'} color="textSecondary" style={{ flex: 1 }}>
                  {b}
                </AppText>
              </View>
            ))}
          </Animated.View>
        </View>
      )}
    </FitPage>
  );
};

// ─────────────────────────────────────────── what happened
type ResultProps = {
  art: LottieName | 'loader' | 'clock';
  title: string;
  body: string;
  note?: string;
  /** No balance pill and no close button while a payment is running or done. */
  top?: { credits: number; onClose: () => void };
  children?: React.ReactNode;
  footer?: React.ReactNode;
};

const Result = ({ art, title, body, note, top, children, footer }: ResultProps) => {
  const insets = useSafeAreaInsets();
  return (
    <FitPage
      glow={art === 'loader' || art === 'clock' ? 'center' : false}
      minHero={[230, 180, 110]}
      below={0.25}
      footer={footer ? <View style={[styles.pad, { paddingBottom: Math.max(insets.bottom, spacing.md) }]}>{footer}</View> : undefined}
      hero={(h) => {
        const size = Math.min(h, 330);
        return (
          <>
            <View style={styles.art}>
              {art === 'loader' ? (
                <BrandLoader size={Math.min(128, h * 0.6)} />
              ) : art === 'clock' ? (
                <View style={styles.clock}>
                  <Icon name="clock" size={44} color={colors.violetSoft} />
                </View>
              ) : (
                <Lottie name={art} loop={false} style={{ width: size * 1.15, height: size * 1.15 }} />
              )}
            </View>
            <TopRow credits={top?.credits} onClose={top?.onClose} />
          </>
        );
      }}
    >
      {(density) => (
        <View style={[styles.pad, { gap: [spacing.lg, spacing.md, spacing.sm][density], paddingBottom: spacing.sm }]}>
          <Animated.View entering={enterUp(stagger(1))} style={{ gap: spacing.xs }} accessibilityLiveRegion="polite">
            <AppText align="center" maxScale={FONT_CAP_TIGHT} accessibilityRole="header" style={[styles.title, TITLE_SIZE[density]]}>
              {title}
            </AppText>
            <AppText variant="bodyRegular" color="textSecondary" align="center">
              {body}
            </AppText>
          </Animated.View>
          <Animated.View entering={enterUp(stagger(2))}>{children}</Animated.View>
          {note ? (
            <AppText variant="caption" color="muted" align="center">
              {note}
            </AppText>
          ) : null}
        </View>
      )}
    </FitPage>
  );
};

/** How long the finished screen stays before it goes back by itself. */
const RETURN_MS = 4000;

/** Paid: the coin animation, then back to the screen the user came from (their draft, or Credits & plan). */
const Success = ({ paid, forVideo }: { paid: { billing: Billing; added: number }; forVideo: boolean }) => {
  const tr = useT();
  const t = tr.billing;
  const insets = useSafeAreaInsets();
  const clock = useSuccessClock();
  const count = useCountUp(clock, paid.added);
  const [auto, setAuto] = useState(false);
  const left = useSharedValue(0);
  const gone = useRef(false);
  /** Once only: a tap just before the timer ends must not go back two screens. */
  const leave = useCallback((go: () => void) => {
    if (gone.current) return;
    gone.current = true;
    go();
  }, []);

  useEffect(() => {
    const buzz = setTimeout(() => void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success), SUCCESS.land);
    let back: ReturnType<typeof setTimeout> | undefined;
    let off = false;
    // With a screen reader the page waits for a tap: reading it takes longer than the timer.
    void AccessibilityInfo.isScreenReaderEnabled().then((reader) => {
      if (reader || off) return;
      setAuto(true);
      left.value = withDelay(SUCCESS.end, withTiming(1, { duration: RETURN_MS, easing: Easing.linear, reduceMotion: ReduceMotion.Never }), ReduceMotion.Never);
      back = setTimeout(() => leave(close), SUCCESS.end + RETURN_MS);
    });
    return () => {
      off = true;
      clearTimeout(buzz);
      clearTimeout(back);
    };
  }, [left, leave]);
  const bar = useAnimatedStyle(() => ({ transform: [{ scaleX: left.value }] }));

  const { credits, plan: now, prices } = paid.billing;
  const videos = videosFor(credits, prices.videoCredits);
  const next = now?.nextChargeAt ? dayMonth(now.nextChargeAt) : '';
  const rows: [string, string, boolean?][] = [[t.balance, String(credits), true]];
  if (now && next) {
    if (now.state === 'trial') rows.push([t.trialEnds, next]);
    rows.push([t.nextPayment, t.amountOn(now.monthlyInr, next)]);
  }
  return (
    <FitPage
      glow={false}
      minHero={[230, 180, 110]}
      below={0.15}
      hero={(h) => <SuccessArt clock={clock} height={h} />}
      footer={
        <Animated.View entering={enterUp(SUCCESS.end - 200)} style={[styles.pad, { gap: spacing.sm, paddingBottom: Math.max(insets.bottom, spacing.sm) }]}>
          <View style={{ gap: 6, opacity: auto ? 1 : 0 }}>
            <AppText variant="caption" color="muted" align="center">
              {forVideo ? t.backToVideo : t.backToScreen}
            </AppText>
            <View style={styles.track}>
              <Animated.View style={[styles.trackFill, bar]}>
                <GradientFill style={{ flex: 1 }} />
              </Animated.View>
            </View>
          </View>
          <Button label={forVideo ? t.continueVideo : tr.common.done} onPress={() => leave(close)} />
          <Link label={t.seePlan} onPress={() => leave(seePlan)} />
        </Animated.View>
      }
    >
      {(density) => (
        <View style={[styles.pad, { gap: [spacing.lg, spacing.md, spacing.sm][density], paddingBottom: spacing.sm }]}>
          <View style={{ gap: spacing.sm }}>
            <Animated.View entering={enterUp(SUCCESS.words)}>
              <PaidLabel label={t.paidLabel} />
            </Animated.View>
            <Animated.View entering={enterUp(SUCCESS.count - 50)}>
              <AppText
                align="center" maxScale={FONT_CAP_TIGHT} accessibilityRole="header" accessibilityLabel={t.addedTitle(paid.added)}
                style={[styles.title, TITLE_SIZE[density], { fontVariant: ['tabular-nums'] }]}
              >
                {t.addedTitle(count)}
              </AppText>
            </Animated.View>
            <Animated.View entering={enterUp(SUCCESS.count + 50)}>
              <AppText variant="bodyRegular" color="textSecondary" align="center">
                {forVideo ? t.addedForVideo(videos) : t.enoughFor(videos)}
              </AppText>
            </Animated.View>
          </View>
          <Animated.View entering={enterUp(SUCCESS.count + 250)} style={{ gap: spacing.sm }}>
            <Facts rows={rows} />
            <AppText variant="caption" color="muted" align="center">
              {t.cancelAnytime}
            </AppText>
          </Animated.View>
        </View>
      )}
    </FitPage>
  );
};

/**
 * The full-screen paywall (Desigma "Paywall v1", 08a–08f) and everything that can happen after it. It lies on top of the
 * create flow, so closing it (or "Continue my video") goes back to the same draft.
 */
export default function Plan() {
  const { from } = useLocalSearchParams<{ from?: string }>();
  const forVideo = from === 'video';
  const tr = useT();
  const t = tr.billing;
  const user = useAuthStore((s) => s.user);
  const { data, isPending, isFetching, refetch } = useBilling();
  const { buy, step, paid, backToOffer } = usePlanPurchase(data);
  const locked = step === 'opening' || step === 'confirming';

  // Prices can change in the admin at any time: always load the newest ones when the paywall opens.
  useEffect(() => void refetch(), [refetch]);
  useEffect(() => {
    if (!locked) return;
    const sub = BackHandler.addEventListener('hardwareBackPress', () => true);
    return () => sub.remove();
  }, [locked]);

  if (!env.credits) return <Redirect href="/(tabs)" />;
  if (isPending || !data) {
    return (
      <Screen fit>
        <TopRow onClose={close} />
        {isPending || isFetching ? (
          <LoadingView fill transparent />
        ) : (
          <View style={[styles.pad, styles.failed]}>
            <AppText variant="title" align="center">
              {t.loadFailed}
            </AppText>
            <Button variant="glass" label={tr.common.tryAgain} onPress={() => void refetch()} />
          </View>
        )}
      </Screen>
    );
  }

  const p = data.prices;
  const plan = data.plan;

  if (step === 'confirming') {
    const trial = data.trialAvailable;
    return (
      <Result key="confirming" art="loader" title={t.confirmTitle} body={t.confirmBody} note={t.confirmNote}>
        <Facts rows={[[trial ? t.trialName(p.trialDays) : t.monthlyName, `₹${trial ? p.trialInr : p.monthlyInr}`, true], [t.creditsLabel, String(trial ? p.trialCredits : p.monthlyCredits)]]} />
      </Result>
    );
  }
  if (step === 'success' && paid) return <Success paid={paid} forVideo={forVideo} />;
  if (step === 'slow') {
    return (
      <Result key="slow" art="clock" title={t.slowTitle} body={t.slowBody} footer={<Button label={t.gotIt} onPress={close} />} />
    );
  }
  if (step === 'not_completed') {
    return (
      <Result
        key="not_completed"
        art="paymentFailed"
        title={t.failTitle}
        body={t.failBody}
        top={{ credits: data.credits, onClose: close }}
        footer={
          <View>
            <Button label={tr.common.tryAgain} onPress={backToOffer} />
            <Link label={t.notNow} onPress={close} />
          </View>
        }
      >
        <Steps
          rows={[
            { icon: 'close', title: t.failNone, body: t.failNoneBody },
            { icon: 'card', title: t.failTaken, body: t.failTakenBody },
            ...(forVideo ? [{ icon: 'check' as const, title: t.failSafe, body: t.failSafeBody }] : []),
          ]}
        />
      </Result>
    );
  }

  // The monthly payment failed; Razorpay tries again by itself, so there is nothing to buy here.
  if (plan?.canCancel && plan.state === 'payment_failed') {
    return (
      <Result
        key="renewal"
        art="paymentFailed"
        title={t.renewTitle(plan.monthlyInr)}
        body={t.renewBody}
        top={{ credits: data.credits, onClose: close }}
        footer={
          <View>
            <Button label={t.seePlan} onPress={seePlan} />
            <Link label={t.getHelp} onPress={() => void openSupport(user)} />
          </View>
        }
      >
        <Steps
          rows={[
            { icon: 'card', title: t.renewCheck, body: t.renewCheckBody },
            { icon: 'refresh', title: t.renewRetry, body: t.renewRetryBody },
            { icon: 'bolt', title: t.renewCredits, body: t.renewCreditsBody(plan.monthlyCredits) },
          ]}
        />
      </Result>
    );
  }
  if (plan?.canCancel && step === 'offer') return <Redirect href="/credits" />; // already subscribed (seen on another phone)

  return <Offer billing={data} onBuy={() => void buy()} busy={step === 'opening'} />;
}

const TITLE_SIZE = [null, { fontSize: 25, lineHeight: 29 }, { fontSize: 22, lineHeight: 26 }] as const;

const styles = StyleSheet.create({
  pad: { paddingHorizontal: screenPadding },
  top: { minHeight: 40, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: screenPadding },
  balance: {
    minHeight: 32, flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: 11, borderRadius: radius.pill, marginLeft: 'auto',
    backgroundColor: colors.goldGlass, borderWidth: 1, borderColor: 'rgba(255,200,87,0.4)',
  },
  posters: { alignItems: 'center', justifyContent: 'center' },
  poster: { position: 'absolute', borderRadius: radius.lg, overflow: 'hidden', borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.surface },
  sheet: {
    paddingHorizontal: screenPadding, paddingTop: spacing.md, gap: spacing.sm, backgroundColor: colors.surface, borderTopWidth: 1, borderColor: colors.border,
    borderTopLeftRadius: radius.xxl, borderTopRightRadius: radius.xxl,
  },
  fade: { position: 'absolute', left: -400, right: -400, bottom: 0 },
  words: { alignItems: 'center', gap: spacing.xs, paddingHorizontal: screenPadding, marginTop: -spacing.lg },
  badge: { borderRadius: radius.pill, paddingHorizontal: 14, paddingVertical: 5, marginBottom: spacing.xs },
  title: { fontFamily: fonts.displayHeavy, fontSize: 29, lineHeight: 33, color: colors.text },
  benefit: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  tick: { width: 18, height: 18, borderRadius: 9, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(43,217,124,0.16)' },
  legal: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', columnGap: spacing.sm, marginVertical: -spacing.sm },
  link: { alignSelf: 'center', minHeight: 40, justifyContent: 'center', paddingHorizontal: spacing.md },
  fact: { minHeight: 46, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.md, paddingVertical: spacing.sm },
  factLine: { borderTopWidth: 1, borderColor: colors.border },
  factValue: { fontSize: 14, textAlign: 'right', flexShrink: 1 },
  stepRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  stepIcon: { width: 34, height: 34, borderRadius: 17, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.glassStrong },
  art: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  clock: { width: 96, height: 96, borderRadius: 48, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(124,92,255,0.2)', borderWidth: 1.5, borderColor: colors.violet },
  track: { height: 4, borderRadius: 2, overflow: 'hidden', backgroundColor: colors.glassStrong },
  trackFill: { flex: 1, transformOrigin: 'left' },
  failed: { flex: 1, justifyContent: 'center', gap: spacing.lg },
});
