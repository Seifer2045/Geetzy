import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Animated, {
  cancelAnimation, Easing, interpolate, runOnJS, useAnimatedProps, useAnimatedReaction, useAnimatedStyle, useSharedValue, withTiming, type SharedValue,
} from 'react-native-reanimated';
import Svg, { Circle, Defs, Path, RadialGradient, Stop } from 'react-native-svg';
import { colors, FONT_CAP_TIGHT, fonts } from '@/theme';
import { AppText } from './AppText';

/**
 * The moment after a payment: a gold ₹ coin drops in, flips and lands as a green tick, confetti and credit bolts burst out,
 * and the bolts fly down into the title while it counts up. One linear clock (ms) drives every part, so nothing drifts.
 * Plays once. Reduce Motion jumps to the end: tick, glow and the final number.
 */
export const SUCCESS = { flip: 480, land: 1250, words: 1350, fly: 1800, count: 2100, countEnd: 2750, end: 2850 } as const;
type Clock = SharedValue<number>;

export const useSuccessClock = (): Clock => {
  const clock = useSharedValue(0);
  useEffect(() => {
    clock.value = withTiming(SUCCESS.end, { duration: SUCCESS.end, easing: Easing.linear });
    return () => cancelAnimation(clock);
  }, [clock]);
  return clock;
};

/** 0→1 between two moments of the clock. */
const part = (now: number, from: number, to: number) => {
  'worklet';
  return Math.min(1, Math.max(0, (now - from) / (to - from)));
};
const soft = (x: number) => {
  'worklet';
  return 1 - (1 - x) ** 3;
};

const AnimatedPath = Animated.createAnimatedComponent(Path);
const TICK = 'M30 52 L44 66 L71 37';
const TICK_LENGTH = 60;
const GOLD = ['#FFE3A3', colors.gold, '#E39A1F'] as const;
const GREEN = ['#5BF0A0', colors.success, '#12A85A'] as const;

const Coin = ({ clock, size, drop }: { clock: Clock; size: number; drop: number }) => {
  // One and a half turns: it starts on the ₹ side and stops on the tick side.
  const turn = (now: number) => {
    'worklet';
    const x = part(now, SUCCESS.flip, SUCCESS.land);
    return 540 * (x < 0.5 ? 2 * x * x : 1 - 2 * (1 - x) ** 2);
  };
  const coin = useAnimatedStyle(() => {
    const k = soft(part(clock.value, 0, SUCCESS.flip));
    return {
      opacity: part(clock.value, 0, 140),
      transform: [{ perspective: 900 }, { translateY: -drop * (1 - k) }, { scale: 0.6 + 0.4 * k }, { rotateY: `${turn(clock.value)}deg` }],
    };
  });
  const front = useAnimatedStyle(() => ({ opacity: Math.cos((turn(clock.value) * Math.PI) / 180) >= 0 ? 1 : 0 }));
  const back = useAnimatedStyle(() => ({ opacity: Math.cos((turn(clock.value) * Math.PI) / 180) < 0 ? 1 : 0 }));
  const tick = useAnimatedProps(() => {
    const k = soft(part(clock.value, SUCCESS.land - 120, SUCCESS.land + 260));
    return { strokeDashoffset: TICK_LENGTH * (1 - k), opacity: k > 0 ? 1 : 0 };
  });
  const face = [styles.face, { borderRadius: size / 2 }];
  const rim = { position: 'absolute' as const, inset: size * 0.07, borderRadius: size / 2, borderWidth: 2, borderColor: 'rgba(255,255,255,0.4)' };
  return (
    <Animated.View style={[{ width: size, height: size }, coin]}>
      <Animated.View style={[face, front]}>
        <LinearGradient colors={GOLD} start={{ x: 0.1, y: 0 }} end={{ x: 0.9, y: 1 }} style={face}>
          <View style={rim} />
          <AppText maxScale={1} style={{ fontFamily: fonts.extrabold, fontSize: size * 0.46, lineHeight: size * 0.58, color: colors.goldInk }}>
            ₹
          </AppText>
        </LinearGradient>
      </Animated.View>
      {/* Mirrored, because it is seen from behind. */}
      <Animated.View style={[face, { transform: [{ scaleX: -1 }] }, back]}>
        <LinearGradient colors={GREEN} start={{ x: 0.1, y: 0 }} end={{ x: 0.9, y: 1 }} style={face}>
          <View style={rim} />
          <Svg width={size} height={size} viewBox="0 0 100 100">
            <AnimatedPath
              d={TICK} fill="none" stroke={colors.text} strokeWidth={9} strokeLinecap="round" strokeLinejoin="round"
              strokeDasharray={[TICK_LENGTH, TICK_LENGTH]} animatedProps={tick}
            />
          </Svg>
        </LinearGradient>
      </Animated.View>
    </Animated.View>
  );
};

/** A thin wave that runs outwards when the coin lands. */
const Wave = ({ clock, size, delay, color }: { clock: Clock; size: number; delay: number; color: string }) => {
  const style = useAnimatedStyle(() => {
    const x = part(clock.value, SUCCESS.land + delay, SUCCESS.land + delay + 800);
    return { opacity: x > 0 ? 0.75 * (1 - x) : 0, transform: [{ scale: 1 + 1.5 * soft(x) }] };
  });
  return <Animated.View style={[styles.abs, { width: size, height: size, borderRadius: size / 2, borderWidth: 2, borderColor: color }, style]} />;
};

const CONFETTI = Array.from({ length: 22 }, (_, n) => ({
  angle: n * 2.39996, // golden angle: even spread, no visible pattern
  far: 0.62 + ((n * 7) % 5) * 0.11,
  color: [colors.pink, colors.magenta, colors.violet, colors.gold, colors.success][n % 5],
  round: n % 3 === 0,
  spin: (n % 2 ? 1 : -1) * (240 + ((n * 53) % 200)),
  life: 1050 + ((n * 97) % 450),
}));

const Confetti = ({ clock, piece, reach }: { clock: Clock; piece: (typeof CONFETTI)[number]; reach: number }) => {
  const style = useAnimatedStyle(() => {
    const x = part(clock.value, SUCCESS.land - 40, SUCCESS.land - 40 + piece.life);
    const d = reach * piece.far * soft(x);
    return {
      opacity: x > 0 && x < 1 ? interpolate(x, [0, 0.08, 0.6, 1], [0, 1, 1, 0]) : 0,
      transform: [
        { translateX: Math.cos(piece.angle) * d },
        { translateY: Math.sin(piece.angle) * d + reach * 0.5 * x * x }, // falls a little at the end
        { rotate: `${piece.spin * x}deg` },
      ],
    };
  });
  return <Animated.View style={[styles.abs, piece.round ? styles.dot : styles.strip, { backgroundColor: piece.color }, style]} />;
};

const BOLTS = [0, 1, 2, 3, 4, 5, 6, 7] as const;
const BOLT = 26;

/** A credit: jumps out of the coin, waits a moment, then flies down into the number. */
const Bolt = ({ clock, n, reach, target }: { clock: Clock; n: number; reach: number; target: number }) => {
  const angle = -Math.PI / 2 + ((n + 0.5) * 2 * Math.PI) / BOLTS.length;
  const x0 = Math.cos(angle) * reach * 0.66;
  const y0 = Math.sin(angle) * reach * 0.66;
  const start = SUCCESS.fly + n * 65;
  const style = useAnimatedStyle(() => {
    const jump = soft(part(clock.value, SUCCESS.land, SUCCESS.land + 420));
    const f = part(clock.value, start, start + 460);
    const go = f * f * (3 - 2 * f);
    return {
      opacity: jump === 0 || f === 1 ? 0 : interpolate(f, [0, 0.85, 1], [1, 1, 0]),
      transform: [
        { translateX: x0 * jump * (1 - go) },
        { translateY: y0 * jump * (1 - go) + target * go * go },
        { scale: jump * (1 - 0.45 * go) },
      ],
    };
  });
  return (
    <Animated.View style={[styles.abs, styles.bolt, style]}>
      <Svg width={BOLT} height={BOLT} viewBox="0 0 24 24">
        <Path d="M13 2L4 14h7l-1 8 9-12h-7z" fill={colors.gold} stroke={GOLD[0]} strokeWidth={1} strokeLinejoin="round" />
      </Svg>
    </Animated.View>
  );
};

const Glow = ({ clock, size }: { clock: Clock; size: number }) => {
  const style = useAnimatedStyle(() => {
    const k = soft(part(clock.value, SUCCESS.land - 200, SUCCESS.land + 500));
    return { opacity: k, transform: [{ scale: 0.5 + 0.5 * k }] };
  });
  return (
    <Animated.View style={[styles.abs, style]}>
      <Svg width={size} height={size} viewBox="0 0 100 100">
        <Defs>
          <RadialGradient id="paidGlow" cx="50%" cy="50%" r="50%">
            <Stop offset="0" stopColor={colors.success} stopOpacity={0.4} />
            <Stop offset="0.45" stopColor={colors.violet} stopOpacity={0.2} />
            <Stop offset="1" stopColor={colors.violet} stopOpacity={0} />
          </RadialGradient>
        </Defs>
        <Circle cx={50} cy={50} r={50} fill="url(#paidGlow)" />
      </Svg>
    </Animated.View>
  );
};

/** Fills the picture area of a FitPage. `height` = that area; the bolts land just under it, on the title. */
export const SuccessArt = ({ clock, height }: { clock: Clock; height: number }) => {
  const size = Math.min(height, 330);
  const coin = size * 0.4;
  return (
    <View style={styles.art} pointerEvents="none" importantForAccessibility="no-hide-descendants">
      <Glow clock={clock} size={size * 1.5} />
      <Wave clock={clock} size={coin} delay={0} color={colors.success} />
      <Wave clock={clock} size={coin} delay={170} color={colors.violetSoft} />
      {CONFETTI.map((piece, n) => (
        <Confetti key={n} clock={clock} piece={piece} reach={size * 0.52} />
      ))}
      {BOLTS.map((n) => (
        <Bolt key={n} clock={clock} n={n} reach={size * 0.5} target={height / 2 + 44} />
      ))}
      <Coin clock={clock} size={coin} drop={size * 0.35} />
    </View>
  );
};

/** The number in the title, counting up as the bolts arrive. */
export const useCountUp = (clock: Clock, to: number) => {
  const [n, setN] = useState(Math.round(to / 20)); // never "0 credits added"
  useAnimatedReaction(
    () => Math.round((to * Math.max(1, Math.round(20 * soft(part(clock.value, SUCCESS.count, SUCCESS.countEnd))))) / 20),
    (now, before) => {
      if (now !== before) runOnJS(setN)(now);
    },
    [to],
  );
  return n;
};

/** "Payment successful" pill above the title. */
export const PaidLabel = ({ label }: { label: string }) => (
  <View style={styles.paid}>
    <AppText variant="label" maxScale={FONT_CAP_TIGHT} style={{ color: colors.success }}>
      {label}
    </AppText>
  </View>
);

const styles = StyleSheet.create({
  art: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  abs: { position: 'absolute' },
  face: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  dot: { width: 8, height: 8, borderRadius: 4 },
  strip: { width: 6, height: 13, borderRadius: 2 },
  bolt: { width: BOLT, height: BOLT },
  paid: { alignSelf: 'center', borderRadius: 999, paddingHorizontal: 14, paddingVertical: 5, backgroundColor: 'rgba(43,217,124,0.14)' },
});
