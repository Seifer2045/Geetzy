import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withTiming } from 'react-native-reanimated';
import { useT } from '@/i18n';
import { colors, motion, radius, spacing } from '@/theme';
import { AppText } from './AppText';
import { Icon } from './Icon';
import { GradientFill } from './primitives';
import { PressableScale } from './PressableScale';

type Props = {
  /** Short names under the segments ("About", "Sound"…). */
  steps: string[];
  active: number;
  /** Highest step the user has reached: those segments can be tapped to go back. */
  reached: number;
  /** Everything is done (e.g. the song is made): all segments green, nothing to tap. */
  complete?: boolean;
  onSelect?: (i: number) => void;
};

type SegState = 'done' | 'active' | 'ahead' | 'todo';

const Segment = ({ label, state, complete, index, count, onPress }: { label: string; state: SegState; complete: boolean; index: number; count: number; onPress?: () => void }) => {
  const t = useT();
  const reduce = useReducedMotion();
  const target = state === 'todo' ? 0 : 1;
  const fill = useSharedValue(target);
  useEffect(() => {
    fill.value = reduce ? target : withTiming(target, { duration: motion.slideMs, easing: Easing.bezier(0.32, 0.72, 0, 1) });
  }, [target, reduce, fill]);
  const fillStyle = useAnimatedStyle(() => ({ width: `${fill.value * 100}%` }));

  const textColor = state === 'active' ? colors.text : state === 'todo' ? colors.faint : colors.textSecondary;
  const tappable = !complete && state !== 'active' && state !== 'todo' && Boolean(onPress);
  return (
    <PressableScale
      onPress={onPress}
      disabled={!tappable}
      scaleTo={0.96}
      haptic="selection"
      hitSlop={{ top: 10, bottom: 6 }}
      style={styles.segment}
      accessibilityRole="tab"
      accessibilityLabel={t.components.stepRail.a11y(index + 1, count, label, state === 'done' || complete)}
      accessibilityState={{ selected: state === 'active', disabled: !tappable }}
    >
      <View style={styles.track}>
        <Animated.View style={[styles.fill, fillStyle, state === 'ahead' && styles.fillAhead]}>
          {complete ? <View style={[StyleSheet.absoluteFill, { backgroundColor: colors.success }]} /> : <GradientFill style={StyleSheet.absoluteFill} />}
        </Animated.View>
      </View>
      <View style={styles.labelRow}>
        {state === 'done' || complete ? <Icon name="check" size={11} strokeWidth={3} color={complete ? colors.success : colors.textSecondary} /> : null}
        <AppText variant="caption" numberOfLines={1} maxScale={1.1} style={{ color: textColor, flexShrink: 1 }}>
          {label}
        </AppText>
      </View>
    </PressableScale>
  );
};

/** A row of step segments: where the user is in a guided flow, and a way back to finished steps. */
export const StepRail = ({ steps, active, reached, complete = false, onSelect }: Props) => (
  <View style={styles.row} accessibilityRole="tablist">
    {steps.map((label, i) => {
      const state: SegState = complete || i < active ? 'done' : i === active ? 'active' : i <= reached ? 'ahead' : 'todo';
      return <Segment key={label} label={label} state={state} complete={complete} index={i} count={steps.length} onPress={onSelect ? () => onSelect(i) : undefined} />;
    })}
  </View>
);

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: spacing.sm },
  segment: { flex: 1, gap: 7 },
  track: { height: 4, borderRadius: radius.pill, backgroundColor: colors.glassStrong, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: radius.pill, overflow: 'hidden' },
  // A step the user already saw but has gone back from: filled, but quieter than the current one.
  fillAhead: { opacity: 0.4 },
  labelRow: { flexDirection: 'row', alignItems: 'center', gap: 4 },
});
