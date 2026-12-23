import { useEffect } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import Animated, {
  cancelAnimation,
  Easing,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withDelay,
  withRepeat,
  withSequence,
  withTiming,
  type SharedValue,
} from 'react-native-reanimated';
import { useT } from '@/i18n';
import { colors, spacing } from '@/theme';
import { AppText } from '../AppText';
import { BrandMark } from './BrandMark';
import { G, type MarkVariant } from './geometry';
import { GWaveFigure, useGWave } from './GWave';

type LoaderProps = {
  /** Width/height of the mark in px. */
  size?: number;
  variant?: MarkVariant;
  /** Draw the app-icon tile behind the G. */
  tile?: boolean;
  /** Spoken by screen readers. Default "Loading…". */
  label?: string;
};

/** The app's loader: the G draws itself, the bars pop, the spark pings, then it erases and repeats (Desigma "06 · Motion"). */
export const BrandLoader = ({ size = 56, variant = 'color', tile = false, label }: LoaderProps) => {
  const t = useT();
  const reduce = useReducedMotion();
  const values = useGWave('loop', reduce);
  return (
    <View accessible accessibilityRole="progressbar" accessibilityLabel={label ?? t.common.loading}>
      {reduce ? <BrandMark size={size} variant={variant} tile={tile} /> : <GWaveFigure size={size} values={values} variant={variant} tile={tile} />}
    </View>
  );
};

const RATIOS = G.bars.map((b) => b.h / G.bars[0].h).reverse(); // left → right: short, mid, tall

const MiniBar = ({ v, w, h, color }: { v: SharedValue<number>; w: number; h: number; color: string }) => {
  const style = useAnimatedStyle(() => ({ transform: [{ scaleY: v.value }] }));
  return <Animated.View style={[{ width: w, height: h, borderRadius: w / 2, backgroundColor: color }, style]} />;
};

/** The logo's three bars as a tiny equaliser: the loader inside buttons and small tiles. */
export const BrandBars = ({ color = colors.text, height = 18, label }: { color?: string; height?: number; label?: string }) => {
  const t = useT();
  const reduce = useReducedMotion();
  const a = useSharedValue(1);
  const b = useSharedValue(1);
  const c = useSharedValue(1);
  useEffect(() => {
    const vals = [a, b, c];
    if (reduce) {
      vals.forEach((v) => (v.value = 1));
      return;
    }
    const ease = Easing.inOut(Easing.cubic);
    vals.forEach((v, i) => {
      v.value = 0.45;
      v.value = withDelay(
        i * 120,
        withRepeat(withSequence(withTiming(1, { duration: 320, easing: ease }), withTiming(0.45, { duration: 320, easing: ease })), -1),
      );
    });
    return () => vals.forEach((v) => cancelAnimation(v));
  }, [reduce, a, b, c]);
  const w = Math.max(2, Math.round(height * 0.26));
  return (
    <View
      accessible
      accessibilityRole="progressbar"
      accessibilityLabel={label ?? t.common.loading}
      style={[styles.bars, { height, gap: Math.max(2, Math.round(w * 0.6)) }]}
    >
      {[a, b, c].map((v, i) => (
        <MiniBar key={i} v={v} w={w} h={Math.round(height * (RATIOS[i] ?? 1))} color={color} />
      ))}
    </View>
  );
};

type ViewProps = {
  /** Full-screen wait: fills the screen with the app background. */
  fill?: boolean;
  /** Inline wait: keeps this much room so the page doesn't jump when the content arrives. */
  minHeight?: number;
  /** No background (e.g. over the black video screen). */
  transparent?: boolean;
  /** Optional line under the loader. */
  caption?: string;
  /** Spoken by screen readers (default: the caption, else "Loading…"). */
  label?: string;
  size?: number;
  style?: StyleProp<ViewStyle>;
};

/** A centred BrandLoader (+ optional caption): every page or section that is waiting for data. */
export const LoadingView = ({ fill, minHeight, transparent, caption, label, size, style }: ViewProps) => (
  <View
    style={[
      styles.center,
      fill ? styles.fill : null,
      fill && !transparent ? { backgroundColor: colors.bg } : null,
      minHeight ? { minHeight } : null,
      style,
    ]}
  >
    <BrandLoader size={size ?? (fill ? 72 : 56)} label={label ?? caption} />
    {caption ? (
      <AppText variant="bodySm" color="muted" align="center" style={styles.caption}>
        {caption}
      </AppText>
    ) : null}
  </View>
);

const styles = StyleSheet.create({
  bars: { flexDirection: 'row', alignItems: 'center' },
  center: { alignItems: 'center', justifyContent: 'center', paddingVertical: spacing.xl },
  fill: { flex: 1 },
  caption: { marginTop: spacing.md, maxWidth: 280 },
});
