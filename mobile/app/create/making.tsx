import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import Animated, {
  Easing,
  useAnimatedProps,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withRepeat,
  withTiming,
} from 'react-native-reanimated';
import Svg, { Circle, Defs, LinearGradient, Path, Stop } from 'react-native-svg';
import { useQueryClient } from '@tanstack/react-query';
import { billingKey, useGift } from '@/api/hooks';
import { AppText, Button, GlassCard, Icon, Lottie, Screen, Vinyl } from '@/components';
import { env } from '@/config/env';
import { useMakingProgress } from '@/hooks/useMakingProgress';
import { useT, type Messages } from '@/i18n';
import { colors, enterUp, FONT_CAP_TIGHT, fonts, radius, screenPadding, spacing, stagger, useLayout, useMediaSize } from '@/theme';

const AnimatedCircle = Animated.createAnimatedComponent(Circle);
const SIZE = 216;
const STROKE = 8;
const R = (SIZE - STROKE * 2) / 2;
const C = 2 * Math.PI * R;
const MID = SIZE / 2;

/**
 * The steps follow the SAME smooth number as the ring (see useMakingProgress bands), so a step is never
 * "done" while the ring is behind it. The long render is split in two so the list keeps moving.
 */
const STEPS: { key: keyof Messages['making']['steps']; from: number; to: number }[] = [
  { key: 'ready', from: 0, to: 0.1 },
  { key: 'song', from: 0.1, to: 0.3 },
  { key: 'sync', from: 0.3, to: 0.8 },
  { key: 'final', from: 0.8, to: 1 },
];
type StepState = 'done' | 'now' | 'todo';

/** Seconds left, rounded up to 5, as words. */
const timeLeft = (sec: number, t: Messages['making']) => {
  if (sec <= 6) return t.almostDone;
  const s = Math.ceil(sec / 5) * 5;
  return s >= 60 ? t.minutesLeft(Math.round(s / 60)) : t.secondsLeft(s);
};

// ---------------------------------------------------------------- step marker
/** A soft breathing dot for the step in progress (still under Reduce Motion). */
const PulseDot = () => {
  const reduce = useReducedMotion();
  const v = useSharedValue(0);
  useEffect(() => {
    if (reduce) return;
    v.value = withRepeat(withTiming(1, { duration: 900, easing: Easing.inOut(Easing.quad) }), -1, true);
  }, [reduce, v]);
  const halo = useAnimatedStyle(() => ({ opacity: 0.35 - v.value * 0.25, transform: [{ scale: 0.7 + v.value * 0.5 }] }));
  return (
    <View style={styles.marker}>
      <Animated.View style={[styles.halo, halo]} />
      <View style={styles.markerNow}>
        <View style={styles.dot} />
      </View>
    </View>
  );
};

const StepMarker = ({ state, index }: { state: StepState; index: number }) => {
  if (state === 'now') return <PulseDot />;
  if (state === 'done') {
    return (
      <View style={[styles.marker, styles.markerDone]}>
        <Svg width={14} height={14} viewBox="0 0 24 24">
          <Path d="M5 12.5l4.5 4.5L19 7.5" stroke="#FFFFFF" strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round" fill="none" />
        </Svg>
      </View>
    );
  }
  return (
    <View style={[styles.marker, styles.markerTodo]}>
      <AppText variant="micro" style={{ color: colors.faint, letterSpacing: 0 }}>
        {String(index + 1)}
      </AppText>
    </View>
  );
};

/** Thin bar under the step in progress: how far THIS step is. */
const StepBar = ({ value }: { value: number }) => {
  const w = useSharedValue(value);
  useEffect(() => {
    w.value = withTiming(value, { duration: 160, easing: Easing.linear });
  }, [value, w]);
  const fill = useAnimatedStyle(() => ({ width: `${Math.max(0.04, Math.min(1, w.value)) * 100}%` }));
  return (
    <View style={styles.stepTrack}>
      <Animated.View style={[styles.stepFill, fill]} />
    </View>
  );
};

// ---------------------------------------------------------------- screen
export default function Making() {
  const t = useT();
  const { giftId } = useLocalSearchParams<{ giftId: string }>();
  const { data: gift } = useGift(giftId);
  const status = gift?.status ?? 'queued';
  const { progress, remainingSec, finished } = useMakingProgress(gift);
  const { isShort, textScale } = useLayout();
  // Everything but the ring: gaps + % + title + step card + footer (the text parts grow with the font size).
  const ringSize = useMediaSize({ aspect: 1, reserve: (isShort ? 234 : 258) + 247 * textScale, minHeight: 120, maxHeight: SIZE }).height;

  // Ring + the bright head at its end, both driven by the smooth number.
  const p = useSharedValue(0);
  useEffect(() => {
    p.value = withTiming(progress, { duration: 140, easing: Easing.linear });
  }, [progress, p]);
  const ringProps = useAnimatedProps(() => ({ strokeDashoffset: C * (1 - p.value) }));
  const headProps = useAnimatedProps(() => {
    const a = -Math.PI / 2 + 2 * Math.PI * p.value;
    return { cx: MID + R * Math.cos(a), cy: MID + R * Math.sin(a), opacity: p.value > 0.01 ? 1 : 0 };
  });

  // A failed video gives its credits back: show the new balance.
  const qc = useQueryClient();
  useEffect(() => {
    if (env.credits && status === 'failed') void qc.invalidateQueries({ queryKey: billingKey });
  }, [qc, status]);

  // Move on only once the bar has visibly reached 100%.
  useEffect(() => {
    if (!finished) return;
    const id = setTimeout(() => router.replace({ pathname: '/create/preview', params: { giftId } }), 550);
    return () => clearTimeout(id);
  }, [finished, giftId]);

  if (status === 'failed') {
    return (
      <Screen glow="center" scroll={false} contentStyle={styles.root}>
        <Animated.View entering={enterUp(stagger(0))} style={{ alignItems: 'center', gap: 10, marginTop: 80 }}>
          <View style={styles.failBadge}>
            <Icon name="alertCircle" size={34} color={colors.danger} strokeWidth={1.7} />
          </View>
          <AppText variant="h3" align="center" style={styles.title}>
            {t.making.failTitle}
          </AppText>
          <AppText variant="bodySm" color="muted" align="center" style={{ maxWidth: 300 }}>
            {env.credits ? t.billing.failedVideo : t.making.failBody}
          </AppText>
        </Animated.View>
        <View style={{ flex: 1 }} />
        <View style={{ alignSelf: 'stretch', gap: 10 }}>
          <Button label={t.common.tryAgain} onPress={() => router.dismissTo('/create/templates')} />
          <Button variant="glass" label={t.making.goToLibrary} onPress={() => router.dismissTo('/(tabs)/library')} />
        </View>
      </Screen>
    );
  }

  const pct = Math.round(progress * 100);
  // The ring takes the height that is left, so the "Notify me" button shows without scrolling on short phones too.
  const roomy = !isShort;
  const ring = Math.round(ringSize);
  const k = ring / SIZE;
  const title = gift?.forSelf ? t.making.titleSelf : gift?.recipientName ? t.making.titleFor(gift.recipientName) : t.making.titleThem;

  return (
    <Screen glow="center" scroll={false} contentStyle={[styles.root, roomy ? null : styles.rootShort]}>
      {/* The ring: one smooth number, a gradient arc with a bright head, the record spinning inside */}
      <Animated.View entering={enterUp(stagger(0))} style={[styles.ringWrap, { width: ring, height: ring }]}>
        <Svg width={ring} height={ring} viewBox={`0 0 ${SIZE} ${SIZE}`} style={StyleSheet.absoluteFill}>
          <Defs>
            <LinearGradient id="ring" x1="0" y1="0" x2={SIZE} y2={SIZE} gradientUnits="userSpaceOnUse">
              <Stop offset="0" stopColor={colors.pink} />
              <Stop offset="0.55" stopColor="#C04CF0" />
              <Stop offset="1" stopColor={colors.violet} />
            </LinearGradient>
          </Defs>
          <Circle cx={MID} cy={MID} r={R} stroke="rgba(255,255,255,0.07)" strokeWidth={STROKE} fill="none" />
          <AnimatedCircle
            cx={MID}
            cy={MID}
            r={R}
            stroke="url(#ring)"
            strokeWidth={STROKE}
            strokeLinecap="round"
            fill="none"
            strokeDasharray={`${C} ${C}`}
            animatedProps={ringProps}
            transform={`rotate(-90 ${MID} ${MID})`}
          />
          <AnimatedCircle r={STROKE * 0.95} fill="#FFFFFF" fillOpacity={0.22} animatedProps={headProps} />
          <AnimatedCircle r={STROKE * 0.42} fill="#FFFFFF" animatedProps={headProps} />
        </Svg>
        <Vinyl size={Math.round(128 * k)} spinMs={3000} />
        <Lottie name="notes" style={[styles.notes, { width: 150 * k, height: 150 * k, top: -36 * k, right: -40 * k }]} />
      </Animated.View>

      <Animated.View entering={enterUp(stagger(1))} style={styles.copy}>
        <AppText style={[styles.pct, roomy ? null : styles.pctShort]} maxScale={1.1} accessibilityLiveRegion="polite" accessibilityLabel={t.making.percent(pct)}>
          {pct}
          <AppText style={[styles.pctSign, roomy ? null : styles.pctSignShort]} maxScale={1.1}>
            %
          </AppText>
        </AppText>
        <AppText style={styles.title} align="center" maxScale={FONT_CAP_TIGHT}>
          {title}
        </AppText>
        <AppText variant="bodySm" color="muted" align="center">
          {timeLeft(remainingSec, t.making)}
        </AppText>
      </Animated.View>

      {/* Timeline: each step owns a slice of the same bar */}
      <Animated.View entering={enterUp(stagger(2))} style={{ alignSelf: 'stretch' }}>
        <GlassCard tone="soft" padding={16} rounded={radius.xl}>
          {STEPS.map((s, i) => {
            const state: StepState = progress >= s.to - 0.0005 ? 'done' : progress >= s.from ? 'now' : 'todo';
            const last = i === STEPS.length - 1;
            return (
              <View key={s.key} style={styles.row}>
                <View style={styles.rail}>
                  <StepMarker state={state} index={i} />
                  {!last ? <View style={[styles.connector, state === 'done' && styles.connectorDone]} /> : null}
                </View>
                <View style={[styles.rowBody, !last && { paddingBottom: spacing.md }]}>
                  <View style={styles.rowHead}>
                    <AppText
                      variant={state === 'now' ? 'label' : 'body'}
                      style={{ flex: 1, fontSize: 14, color: state === 'todo' ? colors.disabled : state === 'done' ? colors.textSecondary : colors.text }}
                    >
                      {t.making.steps[s.key]}
                    </AppText>
                    {state === 'done' ? (
                      <AppText variant="caption" color="faint" maxScale={FONT_CAP_TIGHT}>
                        {t.making.stepDone}
                      </AppText>
                    ) : state === 'now' ? (
                      <AppText variant="caption" color="pinkSoft" maxScale={FONT_CAP_TIGHT}>
                        {t.making.stepNow}
                      </AppText>
                    ) : null}
                  </View>
                  {state === 'now' ? <StepBar value={(progress - s.from) / (s.to - s.from)} /> : null}
                </View>
              </View>
            );
          })}
        </GlassCard>
      </Animated.View>

      <View style={{ flex: 1, minHeight: 8 }} />
      <View style={styles.footer}>
        <AppText variant="caption" color="faint" align="center">
          {t.making.footer}
        </AppText>
        <Button variant="glass" label={t.making.notifyMe} icon={<Icon name="bell" size={18} />} onPress={() => router.dismissTo('/(tabs)/library')} />
      </View>
    </Screen>
  );
}

const MARKER = 26;

const styles = StyleSheet.create({
  root: { alignItems: 'center', paddingHorizontal: screenPadding, gap: 18, paddingTop: 28 },
  rootShort: { gap: 12, paddingTop: 12 },
  ringWrap: { alignItems: 'center', justifyContent: 'center' },
  notes: { position: 'absolute' },
  copy: { alignItems: 'center', gap: 2 },
  // Display face (Baloo 2): the number and the title carry the screen.
  pct: { fontFamily: fonts.displayHeavy, fontSize: 56, lineHeight: 60, color: colors.text, includeFontPadding: false },
  pctShort: { fontSize: 46, lineHeight: 50 },
  pctSignShort: { lineHeight: 50 },
  pctSign: { fontFamily: fonts.display, fontSize: 28, lineHeight: 60, color: colors.pinkSoft },
  title: { fontFamily: fonts.display, fontSize: 22, lineHeight: 28, color: colors.text, includeFontPadding: false },
  row: { flexDirection: 'row', gap: 12 },
  rail: { width: MARKER, alignItems: 'center' },
  connector: { flex: 1, width: 2, minHeight: 14, marginVertical: 4, borderRadius: 1, backgroundColor: colors.border },
  connectorDone: { backgroundColor: 'rgba(43,217,124,0.45)' },
  rowBody: { flex: 1, gap: 8, minHeight: MARKER, justifyContent: 'flex-start', paddingTop: 4 },
  rowHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  marker: { width: MARKER, height: MARKER, borderRadius: MARKER / 2, alignItems: 'center', justifyContent: 'center' },
  markerDone: { backgroundColor: colors.success },
  markerTodo: { borderWidth: 1.5, borderColor: colors.borderStrong },
  markerNow: {
    width: MARKER,
    height: MARKER,
    borderRadius: MARKER / 2,
    borderWidth: 2,
    borderColor: colors.pink,
    backgroundColor: 'rgba(255,77,141,0.14)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  halo: { position: 'absolute', width: MARKER, height: MARKER, borderRadius: MARKER / 2, backgroundColor: colors.pink },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.pink },
  stepTrack: { height: 3, borderRadius: radius.pill, backgroundColor: colors.glassStrong, overflow: 'hidden' },
  stepFill: { height: '100%', borderRadius: radius.pill, backgroundColor: colors.pink },
  footer: { alignSelf: 'stretch', gap: 10 },
  failBadge: {
    width: 76,
    height: 76,
    borderRadius: 38,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255,92,92,0.12)',
    borderWidth: 1,
    borderColor: 'rgba(255,92,92,0.35)',
    marginBottom: 6,
  },
});
