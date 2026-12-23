import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { create } from 'zustand';
import { useT } from '@/i18n';
import { colors, enterUp, exitDown, fonts, gradients, radius, shadows, spacing } from '@/theme';
import { AppText } from './AppText';
import { GradientFill } from './primitives';
import { Icon, type IconName } from './Icon';
import { PressableScale } from './PressableScale';

const UNDO_MS = 4000;

type Toast = { id: number; message: string; icon: IconName; onUndo: () => void };

const useUndoStore = create<{ toast: Toast | null; set: (t: Toast | null) => void }>((set) => ({
  toast: null,
  set: (toast) => set({ toast }),
}));

let seq = 0;
let timer: ReturnType<typeof setTimeout> | null = null;

const hide = () => {
  if (timer) clearTimeout(timer);
  timer = null;
  useUndoStore.getState().set(null);
};

/**
 * "Notification deleted · Undo" for 4 s (Desigma "Notifications v1" N11). A new toast replaces the current one; the
 * earlier action then simply stays done. Needs <UndoToastHost /> on the screen.
 */
export const showUndo = (t: { message: string; icon: IconName; onUndo: () => void }) => {
  if (timer) clearTimeout(timer);
  seq += 1;
  useUndoStore.getState().set({ ...t, id: seq });
  timer = setTimeout(hide, UNDO_MS);
};

export const hideUndo = hide;

/** Mount once per screen that uses showUndo (it floats above the bottom safe area). */
export const UndoToastHost = () => {
  const t = useT();
  const toast = useUndoStore((s) => s.toast);
  const insets = useSafeAreaInsets();
  useEffect(() => hide, []); // leaving the screen drops the toast
  if (!toast) return null;
  return (
    <View pointerEvents="box-none" style={[styles.host, { bottom: insets.bottom + spacing.lg }]}>
      <Animated.View key={toast.id} entering={enterUp()} exiting={exitDown} style={styles.toast} accessibilityLiveRegion="polite">
        <View style={styles.iconWrap}>
          <Icon name={toast.icon} size={16} color={colors.textSecondary} />
        </View>
        <AppText variant="bodySm" style={styles.message} numberOfLines={1}>
          {toast.message}
        </AppText>
        <PressableScale
          onPress={() => {
            hide();
            toast.onUndo();
          }}
          hitSlop={12}
          accessibilityRole="button"
          accessibilityLabel={`${t.common.undo}: ${toast.message}`}
        >
          <AppText variant="label" maxScale={1.15} style={styles.undo}>
            {t.common.undo}
          </AppText>
        </PressableScale>
        <Countdown />
      </Animated.View>
    </View>
  );
};

/** The thin line under the text that runs out in 4 s. */
const Countdown = () => {
  const left = useSharedValue(1);
  useEffect(() => {
    left.value = withTiming(0, { duration: UNDO_MS, easing: Easing.linear });
  }, [left]);
  const style = useAnimatedStyle(() => ({ width: `${left.value * 100}%` }));
  return (
    <View style={styles.track} pointerEvents="none">
      <Animated.View style={[styles.fillWrap, style]}>
        <GradientFill colors={gradients.brand} style={StyleSheet.absoluteFill} />
      </Animated.View>
    </View>
  );
};

const styles = StyleSheet.create({
  host: { position: 'absolute', left: 0, right: 0, alignItems: 'center', paddingHorizontal: spacing.xl },
  toast: {
    alignSelf: 'stretch',
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    minHeight: 52,
    paddingLeft: spacing.sm + 2,
    paddingRight: spacing.lg + 2,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceRaised,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    overflow: 'hidden',
    ...shadows.float,
  },
  iconWrap: { width: 28, height: 28, borderRadius: 14, backgroundColor: colors.glassStrong, alignItems: 'center', justifyContent: 'center' },
  message: { flex: 1, color: colors.text, fontFamily: fonts.medium },
  undo: { color: colors.pinkSoft, fontFamily: fonts.bold, fontSize: 14 },
  track: { position: 'absolute', left: spacing.xxl, right: spacing.xxl, bottom: 4, height: 2, borderRadius: 1, backgroundColor: colors.glass, overflow: 'hidden' },
  fillWrap: { height: 2 },
});
