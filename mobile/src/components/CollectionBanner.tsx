import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import { useIsFocused } from 'expo-router';
import Animated, {
  Easing,
  FadeIn,
  FadeOut,
  LinearTransition,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from 'react-native-reanimated';
import { useTypewriter } from '@/hooks/useTypewriter';
import { useT } from '@/i18n';
import { colors, radius, useLayout } from '@/theme';
import { AppText } from './AppText';
import { Icon, type IconName } from './Icon';
import { DiyaArt } from './Illustrations';
import { GradientFill } from './primitives';
import { PressableScale } from './PressableScale';

export type Collection = {
  /** Category slug (tap = filter Explore by it). */
  id: string;
  title: string;
  icon: IconName;
  colors: readonly [string, string];
};

/** Deep violet on the left keeps the white title readable on every category colour. */
const INK = '#2A1466';

/** Blinking caret after the typed title (steady while letters appear, blinks while it waits). */
const Caret = ({ blinking }: { blinking: boolean }) => {
  const o = useSharedValue(1);
  useEffect(() => {
    o.value = blinking
      ? withRepeat(withSequence(withTiming(0, { duration: 420 }), withTiming(1, { duration: 420 })), -1, false)
      : withTiming(1, { duration: 80 });
  }, [blinking, o]);
  const style = useAnimatedStyle(() => ({ opacity: o.value }));
  return <Animated.View style={[styles.caret, style]} />;
};

/** Right-hand art: the diya for Shaadi Season, otherwise the category's icon in a soft disc. */
const Art = ({ c }: { c: Collection }) =>
  c.id === 'anniversary' ? (
    <View style={styles.diya}>
      <DiyaArt size={150} />
    </View>
  ) : (
    <View style={styles.art}>
      <View style={styles.disc}>
        <Icon name={c.icon} size={52} color="rgba(255,255,255,0.92)" strokeWidth={1.6} />
      </View>
      <View style={[styles.spark, { top: 18, left: 16 }]} />
      <View style={[styles.spark, { bottom: 30, right: 26, backgroundColor: colors.pinkSoft }]} />
    </View>
  );

/**
 * Explore's featured card. Rotates through the collections: the title types itself, holds, erases and the next one
 * types in; colour, art and the tap target change with it (crossfade). No price or count on the card. Paused when Explore is not visible;
 * Reduce Motion = the whole title changes with a fade, no typing.
 */
export const CollectionBanner = ({ collections, onOpen }: { collections: Collection[]; onOpen: (id: string) => void }) => {
  const t = useT().explore;
  const focused = useIsFocused();
  const reduce = useReducedMotion();
  const tw = useTypewriter(
    collections.map((c) => c.title),
    { active: focused, still: reduce },
  );
  const { tightScale, isNarrow } = useLayout();
  const c = collections[tw.index] ?? collections[0];
  if (!c) return null;

  return (
    <PressableScale onPress={() => onOpen(c.id)} accessibilityRole="button" accessibilityLabel={t.collectionA11y(tw.full)}>
      <View style={styles.card}>
        {/* Each collection's background fades over the last one. */}
        <Animated.View key={c.id} entering={FadeIn.duration(700)} exiting={FadeOut.duration(700)} style={StyleSheet.absoluteFill}>
          <GradientFill colors={[INK, c.colors[0], c.colors[1]]} style={StyleSheet.absoluteFill} />
          <Art c={c} />
        </Animated.View>

        <View style={styles.badge}>
          <AppText variant="micro" maxScale={1.1} style={{ color: colors.goldInk, letterSpacing: 0.8 }}>
            {t.collection}
          </AppText>
        </View>

        {/* The row keeps one height (no jumping while letters come and go); it follows the font size. */}
        <View style={[styles.titleRow, { height: Math.ceil(TITLE_ROW_H * tightScale) + 4, maxWidth: isNarrow ? '62%' : '70%' }]}>
          <AppText variant="h2" numberOfLines={1} style={styles.title}>
            {tw.text}
          </AppText>
          {reduce ? null : <Caret blinking={!tw.typing} />}
        </View>

        {collections.length > 1 ? (
          <View style={styles.dots}>
            {collections.map((x, i) => (
              <Animated.View
                key={x.id}
                layout={LinearTransition.duration(300).easing(Easing.out(Easing.quad))}
                style={[styles.dot, i === tw.index && styles.dotOn]}
              />
            ))}
          </View>
        ) : null}
      </View>
    </PressableScale>
  );
};

/** Title row height at normal font size (h2 line + room for the caret). */
const TITLE_ROW_H = 36;

const styles = StyleSheet.create({
  card: { minHeight: 150, borderRadius: radius.xl + 2, padding: 18, justifyContent: 'flex-end', overflow: 'hidden', backgroundColor: INK },
  diya: { position: 'absolute', right: -6, top: 0 },
  art: { position: 'absolute', right: 0, top: 0, width: 150, height: 150, alignItems: 'center', justifyContent: 'center' },
  disc: {
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: 'rgba(255,255,255,0.12)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.18)',
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: -14,
  },
  spark: { position: 'absolute', width: 6, height: 6, borderRadius: 3, backgroundColor: colors.gold },
  badge: { alignSelf: 'flex-start', backgroundColor: colors.gold, borderRadius: 8, paddingHorizontal: 8, paddingVertical: 3 },
  titleRow: { flexDirection: 'row', alignItems: 'center', marginTop: 6 },
  title: { flexShrink: 1 },
  caret: { width: 2.5, height: 24, borderRadius: 2, backgroundColor: colors.gold, marginLeft: 3 },
  dots: { flexDirection: 'row', alignItems: 'center', gap: 5, marginTop: 8 },
  dot: { width: 5, height: 5, borderRadius: 3, backgroundColor: 'rgba(255,255,255,0.4)' },
  dotOn: { width: 16, backgroundColor: colors.gold },
});
