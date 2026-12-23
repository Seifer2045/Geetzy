import { useEffect, useId } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, {
  cancelAnimation,
  Easing,
  interpolate,
  useAnimatedProps,
  useAnimatedStyle,
  useSharedValue,
  withDelay,
  withRepeat,
  withSequence,
  withTiming,
  type SharedValue,
} from 'react-native-reanimated';
import Svg, { Defs, Path } from 'react-native-svg';
import { RingPaint, TileBackground } from './BrandMark';
import { G, markColors, markFrame, type MarkVariant } from './geometry';

const AnimatedPath = Animated.createAnimatedComponent(Path);
const BAR_INDEX = [0, 1, 2] as const;
const out = Easing.out(Easing.cubic);
const inOut = Easing.inOut(Easing.cubic);

/** Shared values that drive the G: ring 0→1 = drawn, 1→2 = erased from the start; bars/spark 0 = hidden, 1 = rest. */
export type GWaveValues = {
  ring: SharedValue<number>;
  bars: [SharedValue<number>, SharedValue<number>, SharedValue<number>];
  spark: SharedValue<number>;
};

/** One loop of the loader (ms). Every value's sequence adds up to exactly this, so they never drift apart. */
const LOOP_MS = 1900;

/**
 * The Desigma storyboard ("06 · Motion"):
 * - `loop` (loader): ring draws → bars pop one by one → spark pings → one equaliser beat → ring erases, bars shrink → repeat.
 * - `reveal` (splash): plays once from `delay` and stays: ring draws (the bar closes the G) → bars pop 1.3× → spark → beat.
 * `still` = Reduce Motion: everything shown at rest, no animation.
 */
export function useGWave(mode: 'loop' | 'reveal', still: boolean, delay = 0): GWaveValues {
  const ring = useSharedValue(still ? 1 : 0);
  const b0 = useSharedValue(still ? 1 : 0);
  const b1 = useSharedValue(still ? 1 : 0);
  const b2 = useSharedValue(still ? 1 : 0);
  const spark = useSharedValue(still ? 1 : 0);

  useEffect(() => {
    const bars = [b0, b1, b2];
    if (still) {
      ring.value = 1;
      bars.forEach((b) => (b.value = 1));
      spark.value = 1;
      return;
    }
    if (mode === 'reveal') {
      ring.value = withDelay(delay, withTiming(1, { duration: 600, easing: out }));
      bars.forEach((b, i) => {
        b.value = withDelay(
          delay + 650 + i * 90,
          withSequence(
            withTiming(1.3, { duration: 200, easing: out }),
            withTiming(1, { duration: 160, easing: inOut }),
            withDelay(420 - i * 90, withTiming(0.6, { duration: 150, easing: inOut })),
            withTiming(1, { duration: 170, easing: inOut }),
          ),
        );
      });
      spark.value = withDelay(delay + 1000, withTiming(1, { duration: 280, easing: out }));
    } else {
      ring.value = withRepeat(
        withSequence(
          withTiming(1, { duration: 550, easing: out }),
          withDelay(750, withTiming(2, { duration: 450, easing: inOut })),
          withDelay(150, withTiming(0, { duration: 0 })),
        ),
        -1,
      );
      bars.forEach((b, i) => {
        const d = 450 + i * 80; // pop starts
        const popEnd = d + 320;
        b.value = withRepeat(
          withSequence(
            withDelay(d, withTiming(1.3, { duration: 180, easing: out })),
            withTiming(1, { duration: 140, easing: inOut }),
            withDelay(1000 - popEnd, withTiming(0.6, { duration: 150, easing: inOut })),
            withTiming(1, { duration: 150, easing: inOut }),
            withTiming(0, { duration: 250, easing: inOut }),
            withDelay(LOOP_MS - 1550, withTiming(0, { duration: 0 })),
          ),
          -1,
        );
      });
      spark.value = withRepeat(
        withSequence(
          withDelay(780, withTiming(1, { duration: 260, easing: out })),
          withDelay(260, withTiming(0, { duration: 250, easing: inOut })),
          withDelay(LOOP_MS - 1550, withTiming(0, { duration: 0 })),
        ),
        -1,
      );
    }
    return () => {
      cancelAnimation(ring);
      bars.forEach((b) => cancelAnimation(b));
      cancelAnimation(spark);
    };
  }, [mode, still, delay, ring, b0, b1, b2, spark]);

  return { ring, bars: [b0, b1, b2], spark };
}

const Bar = ({ v, k, f, x, h, color }: { v: SharedValue<number>; k: number; f: { x: number; y: number }; x: number; h: number; color: string }) => {
  const style = useAnimatedStyle(() => ({ opacity: v.value > 0.01 ? 1 : 0, transform: [{ scaleY: Math.max(v.value, 0.001) }] }));
  return (
    <Animated.View
      style={[
        styles.abs,
        {
          left: (x - f.x) * k,
          top: (G.centre - h / 2 - f.y) * k,
          width: G.barWidth * k,
          height: h * k,
          borderRadius: (G.barWidth / 2) * k,
          backgroundColor: color,
        },
        style,
      ]}
    />
  );
};

type FigureProps = { size: number; values: GWaveValues; variant?: MarkVariant; tile?: boolean; spark?: boolean };

/** Draws the G from animated values. Only the ring is SVG; bars and spark are native views (cheap to animate). */
export const GWaveFigure = ({ size, values, variant = 'color', tile = false, spark = true }: FigureProps) => {
  const id = `w${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const c = markColors(variant);
  const f = markFrame(tile);
  const k = size / f.size;
  const L = G.ringLength;

  const ringProps = useAnimatedProps(() => {
    const r = values.ring.value;
    return {
      strokeDashoffset: r <= 1 ? L * (1 - r) : -L * (r - 1),
      // A zero-length dash still shows a round-cap dot: keep the ring invisible at the very start and end.
      opacity: r <= 1 ? interpolate(r, [0, 0.04], [0, 1], 'clamp') : interpolate(r, [1.94, 2], [1, 0], 'clamp'),
    };
  });
  const s = G.spark;
  const sparkStyle = useAnimatedStyle(() => ({
    opacity: values.spark.value > 0.01 ? 1 : 0,
    transform: [{ scale: values.spark.value }, { rotate: `${(1 - values.spark.value) * 45}deg` }],
  }));

  return (
    <View style={{ width: size, height: size }}>
      <Svg width={size} height={size} viewBox={`${f.x} ${f.y} ${f.size} ${f.size}`}>
        {c.ring === null ? (
          <Defs>
            <RingPaint id={`${id}-ring`} />
          </Defs>
        ) : null}
        {tile ? <TileBackground id={id} /> : null}
        <AnimatedPath
          d={G.ringPath}
          fill="none"
          stroke={c.ring ?? `url(#${id}-ring)`}
          strokeWidth={G.weight}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={[L, L]}
          animatedProps={ringProps}
        />
      </Svg>
      {BAR_INDEX.map((i) => (
        <Bar key={i} v={values.bars[i]} k={k} f={f} x={G.bars[i].x} h={G.bars[i].h} color={c.bars} />
      ))}
      {spark && size >= 28 ? (
        <Animated.View
          style={[styles.abs, { left: (s.cx - s.r - f.x) * k, top: (s.cy - s.r - f.y) * k, width: 2 * s.r * k, height: 2 * s.r * k }, sparkStyle]}
        >
          <Svg width={2 * s.r * k} height={2 * s.r * k} viewBox={`${s.cx - s.r} ${s.cy - s.r} ${2 * s.r} ${2 * s.r}`}>
            <Path d={G.sparkPath} fill={c.spark} />
          </Svg>
        </Animated.View>
      ) : null}
    </View>
  );
};

const styles = StyleSheet.create({ abs: { position: 'absolute' } });
