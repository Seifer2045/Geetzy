import { useEffect, useMemo, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, {
  Easing,
  cancelAnimation,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withRepeat,
  withTiming,
} from 'react-native-reanimated';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import { LinearGradient } from 'expo-linear-gradient';
import * as Haptics from 'expo-haptics';
import Svg, { Defs, G, Mask, Path, Rect, LinearGradient as SvgGradient, Stop } from 'react-native-svg';
import { useT } from '@/i18n';
import { colors, radius } from '@/theme';
import { AppText } from '../AppText';
import { Icon } from '../Icon';

import { BrandLoader } from '../brand/BrandLoader';
type Props = {
  width: number;
  height: number;
  /** Already scratched before (the result is known): show the prize, no coating. */
  revealed: boolean;
  /** First touch: ask the server for the result while the user scratches. */
  onStart: () => void;
  /** Enough is scratched off: the rest of the coating fades away. */
  onRevealed: () => void;
  /** What is under the coating. Null = the result is still on its way (a small spinner shows). */
  children: React.ReactNode | null;
};

const BRUSH = 38;
const GRID_X = 12;
const GRID_Y = 10;
const REVEAL_AT = 0.55;

/**
 * A scratch card: a foil coating over the prize, scratched away with a finger.
 * The coating is an SVG shape with a mask; every finger stroke is drawn into the mask as a thick round line, so it cuts
 * through the foil. Progress is counted on a 12×10 grid; at 55% the rest fades out. No Skia needed.
 */
export const ScratchCard = ({ width, height, revealed, onStart, onRevealed, children }: Props) => {
  const t = useT();
  const reduceMotion = useReducedMotion();
  const [strokes, setStrokes] = useState<string[]>([]);
  const current = useRef('');
  const started = useRef(false);
  const done = useRef(revealed);
  const cells = useRef(new Set<number>());
  const lastTick = useRef(0);
  const coat = useSharedValue(revealed ? 0 : 1);
  const shimmer = useSharedValue(0);

  useEffect(() => {
    if (revealed || reduceMotion) return;
    shimmer.value = withRepeat(withTiming(1, { duration: 1800, easing: Easing.inOut(Easing.quad) }), -1, false);
    return () => cancelAnimation(shimmer);
  }, [revealed, reduceMotion, shimmer]);

  const reveal = () => {
    if (done.current) return;
    done.current = true;
    cancelAnimation(shimmer);
    coat.value = withTiming(0, { duration: reduceMotion ? 0 : 420 });
    void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    onRevealed();
  };

  const mark = (x: number, y: number) => {
    const r = BRUSH / 2;
    const cw = width / GRID_X;
    const ch = height / GRID_Y;
    for (let gx = Math.max(0, Math.floor((x - r) / cw)); gx <= Math.min(GRID_X - 1, Math.floor((x + r) / cw)); gx++) {
      for (let gy = Math.max(0, Math.floor((y - r) / ch)); gy <= Math.min(GRID_Y - 1, Math.floor((y + r) / ch)); gy++) {
        cells.current.add(gy * GRID_X + gx);
      }
    }
    const size = cells.current.size;
    if (size - lastTick.current >= 8) {
      lastTick.current = size;
      void Haptics.selectionAsync();
    }
    if (size / (GRID_X * GRID_Y) >= REVEAL_AT) reveal();
  };

  const begin = (x: number, y: number) => {
    if (done.current) return;
    if (!started.current) {
      started.current = true;
      cancelAnimation(shimmer);
      shimmer.value = 0;
      onStart();
    }
    current.current = `M${x.toFixed(1)} ${y.toFixed(1)} L${(x + 0.1).toFixed(1)} ${y.toFixed(1)}`;
    setStrokes((s) => [...s, current.current]);
    mark(x, y);
  };

  const move = (x: number, y: number) => {
    if (done.current) return;
    current.current += ` L${x.toFixed(1)} ${y.toFixed(1)}`;
    const path = current.current;
    setStrokes((s) => (s.length ? [...s.slice(0, -1), path] : [path]));
    mark(x, y);
  };

  const pan = useMemo(
    () =>
      Gesture.Pan()
        .runOnJS(true)
        .minDistance(0)
        .onBegin((e) => begin(e.x, e.y))
        .onUpdate((e) => move(e.x, e.y)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [width, height],
  );

  const coatStyle = useAnimatedStyle(() => ({ opacity: coat.value }));
  const shineStyle = useAnimatedStyle(() => ({ transform: [{ translateX: -width + shimmer.value * width * 2.2 }, { rotate: '18deg' }] }));

  return (
    <View style={[styles.wrap, { width, height }]} accessibilityLabel={revealed ? t.popups.scratchOpened : t.popups.scratchA11y}>
      <View style={styles.prize}>{children ?? <BrandLoader size={44} />}</View>
      {revealed ? null : (
        <GestureDetector gesture={pan}>
          <Animated.View style={[StyleSheet.absoluteFill, coatStyle]}>
            <Svg width={width} height={height}>
              <Defs>
                <SvgGradient id="foil" x1="0" y1="0" x2="1" y2="1">
                  <Stop offset="0" stopColor="#D9D2EE" />
                  <Stop offset="0.45" stopColor="#B9AFD6" />
                  <Stop offset="1" stopColor="#CFC6E8" />
                </SvgGradient>
                <Mask id="scratch" x="0" y="0" width={width} height={height} maskUnits="userSpaceOnUse">
                  <Rect x="0" y="0" width={width} height={height} fill="#FFFFFF" />
                  {strokes.map((d, i) => (
                    <Path key={i} d={d} stroke="#000000" strokeWidth={BRUSH} strokeLinecap="round" strokeLinejoin="round" fill="none" />
                  ))}
                </Mask>
              </Defs>
              <G mask="url(#scratch)">
                <Rect x="0" y="0" width={width} height={height} rx={radius.xl} fill="url(#foil)" />
                {/* sprinkle of foil grain */}
                {GRAIN.map(([gx, gy, r], i) => (
                  <Rect key={i} x={gx * width} y={gy * height} width={r} height={r} rx={r / 2} fill="#FFFFFF" opacity={0.35} />
                ))}
              </G>
            </Svg>
            {strokes.length === 0 ? (
              <View style={styles.hint} pointerEvents="none">
                <View style={styles.hintRing}>
                  <Icon name="sparkle" size={26} color="#7E7699" strokeWidth={2} />
                </View>
                <AppText variant="label" style={styles.hintText}>
                  {t.popups.scratchHere}
                </AppText>
              </View>
            ) : null}
            {reduceMotion ? null : (
              <Animated.View style={[styles.shine, { height: height * 1.6, top: -height * 0.3 }, shineStyle]} pointerEvents="none">
                <LinearGradient
                  colors={['rgba(255,255,255,0)', 'rgba(255,255,255,0.45)', 'rgba(255,255,255,0)']}
                  start={{ x: 0, y: 0.5 }}
                  end={{ x: 1, y: 0.5 }}
                  style={StyleSheet.absoluteFill}
                />
              </Animated.View>
            )}
          </Animated.View>
        </GestureDetector>
      )}
    </View>
  );
};

/** Fixed sparkle dots on the foil (x, y as share of the card, size in px). */
const GRAIN: [number, number, number][] = [
  [0.08, 0.14, 3], [0.22, 0.72, 2], [0.36, 0.24, 2], [0.51, 0.86, 3], [0.64, 0.12, 2], [0.78, 0.58, 3], [0.9, 0.3, 2],
  [0.14, 0.44, 2], [0.42, 0.52, 2], [0.7, 0.82, 2], [0.86, 0.9, 3], [0.3, 0.9, 2], [0.58, 0.38, 3], [0.95, 0.66, 2],
];

const styles = StyleSheet.create({
  wrap: { borderRadius: radius.xl, overflow: 'hidden', backgroundColor: '#24183A' },
  prize: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  hint: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center', gap: 12 },
  hintRing: {
    width: 84,
    height: 84,
    borderRadius: 42,
    borderWidth: 1.5,
    borderColor: 'rgba(110,100,140,0.55)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  hintText: { color: '#6E6688' },
  shine: { position: 'absolute', width: 70, left: 0 },
});
