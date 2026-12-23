import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, {
  Easing,
  runOnJS,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withDelay,
  withTiming,
} from 'react-native-reanimated';
import { brand } from '@/config/brand';
import { useT } from '@/i18n';
import { colors, fonts } from '@/theme';
import { AppText } from './AppText';
import { Icon } from './Icon';
import { GlowBackground } from './GlowBackground';
import { GWaveFigure, useGWave } from './brand/GWave';
import { Wordmark } from './brand/Wordmark';

const out = Easing.out(Easing.cubic);
const inOut = Easing.inOut(Easing.cubic);

/** Size of the G on the splash (px). */
const MARK = 132;

type Props = {
  onDone: () => void;
  /** First layout: the root layout hides the native splash here, so the hand-over has no flash. */
  onReady?: () => void;
};

/**
 * Splash = the Desigma storyboard "06 · Motion — splash reveal" (the native splash before it is plain #0A0A0F):
 * 0 ms glow fades in → 200 ms the ring draws itself and its bar closes the G → 850 ms bars pop (1.3×) →
 * 1200 ms spark pings → 1300 ms "geetzy" rises → 1500 ms tagline → 1630 ms one equaliser beat → 2500 ms fade out.
 */
export const AnimatedSplash = ({ onDone, onReady }: Props) => {
  const t = useT();
  const reduce = useReducedMotion();
  const mark = useGWave('reveal', reduce, 200);
  const glow = useSharedValue(0);
  const word = useSharedValue(0);
  const tag = useSharedValue(0);
  const foot = useSharedValue(0);
  const exit = useSharedValue(1);

  useEffect(() => {
    if (reduce) {
      glow.value = word.value = tag.value = foot.value = 1;
      exit.value = withDelay(700, withTiming(0, { duration: 250 }, (f) => f && runOnJS(onDone)()));
      return;
    }
    glow.value = withTiming(1, { duration: 900, easing: out });
    word.value = withDelay(1300, withTiming(1, { duration: 420, easing: out }));
    tag.value = withDelay(1500, withTiming(1, { duration: 400, easing: out }));
    foot.value = withDelay(1600, withTiming(1, { duration: 400 }));
    exit.value = withDelay(2500, withTiming(0, { duration: 300, easing: inOut }, (f) => f && runOnJS(onDone)()));
  }, [reduce, glow, word, tag, foot, exit, onDone]);

  const rootStyle = useAnimatedStyle(() => ({ opacity: exit.value }));
  const glowStyle = useAnimatedStyle(() => ({ opacity: glow.value, transform: [{ scale: 0.5 + 0.5 * glow.value }] }));
  const wordStyle = useAnimatedStyle(() => ({ opacity: word.value, transform: [{ translateY: 18 * (1 - word.value) }] }));
  const tagStyle = useAnimatedStyle(() => ({ opacity: tag.value, transform: [{ translateY: 12 * (1 - tag.value) }] }));
  const footStyle = useAnimatedStyle(() => ({ opacity: foot.value }));

  return (
    <Animated.View
      onLayout={onReady}
      style={[StyleSheet.absoluteFill, styles.root, rootStyle]}
      accessibilityLabel={t.components.splash.loading(brand.name)}
    >
      <Animated.View style={[StyleSheet.absoluteFill, glowStyle]}>
        <GlowBackground variant="center" />
      </Animated.View>
      <View style={styles.center}>
        <GWaveFigure size={MARK} values={mark} />
        <Animated.View style={[styles.word, wordStyle]}>
          <Wordmark size={46} />
        </Animated.View>
        <Animated.View style={tagStyle}>
          <AppText variant="bodySm" color="muted" style={{ fontFamily: fonts.medium, fontSize: 14 }}>
            {t.components.splash.tagline}
          </AppText>
        </Animated.View>
      </View>
      <Animated.View style={[styles.footer, footStyle]}>
        <View style={styles.footerRow}>
          <AppText variant="caption" style={{ color: '#5E5873' }}>
            {t.components.splash.madeBefore}
          </AppText>
          <Icon name="heart" size={12} color={colors.pink} strokeWidth={2.2} />
          <AppText variant="caption" style={{ color: '#5E5873' }}>
            {t.components.splash.madeAfter}
          </AppText>
        </View>
      </Animated.View>
    </Animated.View>
  );
};

const styles = StyleSheet.create({
  root: { backgroundColor: colors.bg, zIndex: 100 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  word: { marginTop: 26, marginBottom: 2 },
  footer: { position: 'absolute', bottom: 48, alignSelf: 'center' },
  footerRow: { flexDirection: 'row', alignItems: 'center', gap: 4 },
});
