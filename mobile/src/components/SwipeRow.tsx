import { useRef, type ReactNode } from 'react';
import { StyleSheet, View, type AccessibilityActionEvent } from 'react-native';
import * as Haptics from 'expo-haptics';
import Swipeable, { type SwipeableMethods } from 'react-native-gesture-handler/ReanimatedSwipeable';
import Animated, { interpolate, useAnimatedStyle, useReducedMotion, type SharedValue } from 'react-native-reanimated';
import { colors, fonts, radius, spacing } from '@/theme';
import { AppText } from './AppText';
import { Icon, type IconName } from './Icon';
import { PressableScale } from './PressableScale';

export type SwipeAction = {
  key: string;
  label: string;
  icon: IconName;
  /** gold = archive, violet = move back, danger = delete (Desigma "Notifications v1" N10 / N12). */
  tone: 'gold' | 'violet' | 'danger';
  onPress: () => void;
};

/** What the row passes to its card, so screen-reader users get the same actions without swiping. */
export type SwipeA11y = {
  accessibilityActions: { name: string; label: string }[];
  onAccessibilityAction: (e: AccessibilityActionEvent) => void;
};

const TILE_W = 68;
const GAP = spacing.sm;

const TONES = {
  gold: { bg: 'rgba(255,200,87,0.14)', border: 'rgba(255,200,87,0.45)', fg: colors.gold },
  violet: { bg: 'rgba(124,92,255,0.18)', border: 'rgba(124,92,255,0.5)', fg: '#B39DFF' },
  danger: { bg: colors.danger, border: colors.danger, fg: colors.text },
} as const;

/** Only one row is open at a time: opening another closes this one. */
let openRow: SwipeableMethods | null = null;

/** Closes whichever row is open (e.g. when the tab changes or the list scrolls). */
export const closeOpenSwipeRow = () => {
  openRow?.close();
  openRow = null;
};

/**
 * A card that slides left to show action tiles on its right (Archive / Delete …). The tiles grow in with the swipe;
 * a tap runs the action and closes the row. Needs GestureHandlerRootView above it (app/_layout.tsx has it).
 */
export const SwipeRow = ({ actions, children }: { actions: SwipeAction[]; children: (a11y: SwipeA11y) => ReactNode }) => {
  const ref = useRef<SwipeableMethods>(null);

  const run = (a: SwipeAction) => {
    ref.current?.close();
    if (openRow === ref.current) openRow = null;
    a.onPress();
  };

  const a11y: SwipeA11y = {
    accessibilityActions: actions.map((a) => ({ name: a.key, label: a.label })),
    onAccessibilityAction: (e) => {
      const a = actions.find((x) => x.key === e.nativeEvent.actionName);
      if (a) a.onPress();
    },
  };

  return (
    <Swipeable
      ref={ref}
      friction={2}
      rightThreshold={40}
      overshootRight={false}
      dragOffsetFromRight={-12}
      onSwipeableWillOpen={() => {
        if (openRow && openRow !== ref.current) openRow.close();
        openRow = ref.current;
        void Haptics.selectionAsync();
      }}
      onSwipeableClose={() => {
        if (openRow === ref.current) openRow = null;
      }}
      renderRightActions={(progress) => (
        <View style={[styles.actions, { width: actions.length * (TILE_W + GAP) }]}>
          {actions.map((a, i) => (
            <ActionTile key={a.key} action={a} index={i} count={actions.length} progress={progress} onPress={() => run(a)} />
          ))}
        </View>
      )}
    >
      {children(a11y)}
    </Swipeable>
  );
};

const ActionTile = ({
  action,
  index,
  count,
  progress,
  onPress,
}: {
  action: SwipeAction;
  index: number;
  count: number;
  progress: SharedValue<number>;
  onPress: () => void;
}) => {
  const reduceMotion = useReducedMotion();
  // The tile nearest the card appears first, the outer one a moment later: reads as "sliding out".
  const start = (count - 1 - index) * 0.15;
  const style = useAnimatedStyle(() => {
    const p = interpolate(progress.value, [start, Math.min(1, start + 0.7)], [0, 1], 'clamp');
    return { opacity: p, transform: [{ scale: reduceMotion ? 1 : 0.7 + 0.3 * p }] };
  });
  const t = TONES[action.tone];
  return (
    <Animated.View style={[styles.tileWrap, style]}>
      <PressableScale
        onPress={onPress}
        haptic="light"
        accessibilityRole="button"
        accessibilityLabel={action.label}
        style={[styles.tile, { backgroundColor: t.bg, borderColor: t.border }]}
      >
        <Icon name={action.icon} size={22} color={t.fg} strokeWidth={2} />
        <AppText variant="caption" style={[styles.label, { color: t.fg }]} numberOfLines={1} maxScale={1.1} adjustsFontSizeToFit minimumFontScale={0.8}>
          {action.label}
        </AppText>
      </PressableScale>
    </Animated.View>
  );
};

const styles = StyleSheet.create({
  actions: { flexDirection: 'row', paddingLeft: GAP, gap: GAP },
  tileWrap: { width: TILE_W },
  tile: {
    flex: 1,
    borderRadius: radius.xl,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  label: { fontFamily: fonts.semibold, fontSize: 11 },
});
