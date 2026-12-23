import { useEffect, useRef } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import Animated, {
  Extrapolation,
  interpolate,
  runOnJS,
  useAnimatedRef,
  useAnimatedScrollHandler,
  useAnimatedStyle,
  useSharedValue,
  type SharedValue,
} from 'react-native-reanimated';
import { colors, radius } from '@/theme';
import { AppText } from './AppText';
import { PressableScale } from './PressableScale';

export type WheelOption<T extends string | number> = { label: string; value: T };

type Props<T extends string | number> = {
  /** Read by screen readers ("Day", "Month"). */
  label: string;
  options: WheelOption<T>[];
  value: T;
  onChange: (value: T) => void;
  style?: StyleProp<ViewStyle>;
};

export const WHEEL_ITEM_H = 44;
const VISIBLE = 5;
const PAD = WHEEL_ITEM_H * Math.floor(VISIBLE / 2);
const FADE_FROM = colors.surface;
const FADE_TO = `${colors.surface}00`;

const tick = () => void Haptics.selectionAsync();

const Row = ({ label, index, y, onPress }: { label: string; index: number; y: SharedValue<number>; onPress: () => void }) => {
  const anim = useAnimatedStyle(() => {
    const d = Math.abs(y.value - index * WHEEL_ITEM_H) / WHEEL_ITEM_H;
    return {
      opacity: interpolate(d, [0, 1, 2], [1, 0.5, 0.22], Extrapolation.CLAMP),
      transform: [{ scale: interpolate(d, [0, 2], [1, 0.84], Extrapolation.CLAMP) }],
    };
  });
  return (
    <PressableScale onPress={onPress} scaleTo={1} style={styles.row} importantForAccessibility="no">
      <Animated.View style={anim}>
        {/* Capped at 1.3x, so the 44 dp row always holds the line (also in Hindi); long month names shrink to fit. */}
        <AppText variant="title" style={styles.rowText} numberOfLines={1} maxScale={1.3} adjustsFontSizeToFit minimumFontScale={0.75}>
          {label}
        </AppText>
      </Animated.View>
    </PressableScale>
  );
};

/**
 * One scroll wheel (like the iOS date picker): rows snap to the centre band, the centred row is the value.
 * Rows fade and shrink away from the centre; a light haptic ticks on every row change.
 */
export const WheelPicker = <T extends string | number>({ label, options, value, onChange, style }: Props<T>) => {
  const index = Math.max(0, options.findIndex((o) => o.value === value));
  const ref = useAnimatedRef<Animated.ScrollView>();
  const y = useSharedValue(index * WHEEL_ITEM_H);
  const lastTick = useSharedValue(index);
  // The index this wheel itself last reported, so a parent update caused by our own scroll does not scroll us again.
  const reported = useRef(index);
  const maxIndex = options.length - 1;
  // Scroll callbacks run later (from the UI thread), so they read the newest props from here.
  const latest = useRef({ options, value, onChange });
  latest.current = { options, value, onChange };

  const report = (i: number) => {
    const { options: opts, value: current, onChange: change } = latest.current;
    const next = Math.min(opts.length - 1, Math.max(0, i));
    reported.current = next;
    const option = opts[next];
    if (option && option.value !== current) change(option.value);
  };

  const settle = (offsetY: number) => report(Math.round(offsetY / WHEEL_ITEM_H));

  const select = (i: number) => {
    const next = Math.min(maxIndex, Math.max(0, i));
    ref.current?.scrollTo({ y: next * WHEEL_ITEM_H, animated: true });
    report(next);
  };

  // Parent changed the value (first open, or the day list got shorter): move the wheel there.
  useEffect(() => {
    if (index === reported.current) return;
    reported.current = index;
    ref.current?.scrollTo({ y: index * WHEEL_ITEM_H, animated: true });
  }, [index, ref]);

  const onScroll = useAnimatedScrollHandler({
    onScroll: (e) => {
      y.value = e.contentOffset.y;
      const i = Math.round(e.contentOffset.y / WHEEL_ITEM_H);
      if (i !== lastTick.value && i >= 0 && i <= maxIndex) {
        lastTick.value = i;
        runOnJS(tick)();
      }
    },
    onEndDrag: (e) => {
      // No fling: the snap is the end. With a fling, onMomentumEnd reports the final row.
      if (Math.abs(e.velocity?.y ?? 0) < 0.05) runOnJS(settle)(e.contentOffset.y);
    },
    onMomentumEnd: (e) => {
      runOnJS(settle)(e.contentOffset.y);
    },
  });

  return (
    <View
      style={[styles.wrap, style]}
      accessible
      accessibilityRole="adjustable"
      accessibilityLabel={label}
      accessibilityValue={{ text: options[index]?.label ?? '' }}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={(e) => select(index + (e.nativeEvent.actionName === 'increment' ? 1 : -1))}
    >
      <View pointerEvents="none" style={styles.band} />
      <Animated.ScrollView
        ref={ref}
        onScroll={onScroll}
        scrollEventThrottle={16}
        showsVerticalScrollIndicator={false}
        snapToInterval={WHEEL_ITEM_H}
        decelerationRate="fast"
        contentOffset={{ x: 0, y: index * WHEEL_ITEM_H }}
        onLayout={() => ref.current?.scrollTo({ y: index * WHEEL_ITEM_H, animated: false })}
        contentContainerStyle={{ paddingVertical: PAD }}
        nestedScrollEnabled
      >
        {options.map((o, i) => (
          <Row key={String(o.value)} label={o.label} index={i} y={y} onPress={() => select(i)} />
        ))}
      </Animated.ScrollView>
      <LinearGradient pointerEvents="none" colors={[FADE_FROM, FADE_TO]} style={[styles.fade, { top: 0 }]} />
      <LinearGradient pointerEvents="none" colors={[FADE_TO, FADE_FROM]} style={[styles.fade, { bottom: 0 }]} />
    </View>
  );
};

const styles = StyleSheet.create({
  wrap: { height: WHEEL_ITEM_H * VISIBLE, overflow: 'hidden' },
  band: {
    position: 'absolute',
    left: 0,
    right: 0,
    top: PAD,
    height: WHEEL_ITEM_H,
    borderRadius: radius.md,
    backgroundColor: colors.glassStrong,
    borderWidth: 1,
    borderColor: 'rgba(255,77,141,0.45)',
  },
  row: { height: WHEEL_ITEM_H, alignItems: 'center', justifyContent: 'center' },
  rowText: { fontSize: 19, paddingHorizontal: 4 },
  fade: { position: 'absolute', left: 0, right: 0, height: PAD - 6 },
});
