import { useEffect, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, useWindowDimensions, View, type StyleProp, type ViewStyle } from 'react-native';
import Animated, { FadeIn, FadeOut, useReducedMotion } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useT } from '@/i18n';
import { colors, enterUp, exitDown, MAX_SHEET_W, motion, radius, spacing } from '@/theme';
import { AppText } from './AppText';

type Props = {
  visible: boolean;
  onClose: () => void;
  title?: string;
  children: React.ReactNode;
  /** Max height as a share of the screen height. */
  maxHeightRatio?: number;
  style?: StyleProp<ViewStyle>;
  /** false = tapping outside does nothing (a choice must be made). Back still calls onClose. */
  dismissible?: boolean;
  /**
   * true (default) = the content scrolls when it is taller than the sheet (big font size, short phone).
   * false = the child scrolls by itself (a FlatList, e.g. Select).
   */
  scroll?: boolean;
};

/**
 * Dark sheet that slides up from the bottom over a dimmed scrim (tap outside or Back closes it; see `dismissible`).
 * The Modal stays mounted for the exit animation, then unmounts.
 */
export const BottomSheet = ({ visible, onClose, title, children, maxHeightRatio = 0.6, style, dismissible = true, scroll = true }: Props) => {
  const t = useT();
  const [mounted, setMounted] = useState(visible);
  const insets = useSafeAreaInsets();
  const { width, height } = useWindowDimensions();
  // Tablets / open foldables: a centred sheet, not a 1000 dp wide one.
  const side = Math.max(0, (width - MAX_SHEET_W) / 2);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    if (visible) {
      setMounted(true);
      return;
    }
    const timer = setTimeout(() => setMounted(false), reduceMotion ? 0 : motion.exitMs);
    return () => clearTimeout(timer);
  }, [visible, reduceMotion]);

  return (
    <Modal visible={mounted} transparent animationType="none" statusBarTranslucent navigationBarTranslucent onRequestClose={onClose}>
      {visible ? (
        <Animated.View
          entering={reduceMotion ? undefined : FadeIn.duration(motion.enterMs)}
          exiting={reduceMotion ? undefined : FadeOut.duration(motion.exitMs)}
          style={styles.scrim}
        >
          <Pressable style={StyleSheet.absoluteFill} onPress={dismissible ? onClose : undefined} accessibilityLabel={dismissible ? t.common.close : undefined} />
        </Animated.View>
      ) : null}
      {visible ? (
        <Animated.View
          entering={reduceMotion ? undefined : enterUp(0)}
          exiting={reduceMotion ? undefined : exitDown}
          style={[styles.sheet, { left: side, right: side, maxHeight: height * maxHeightRatio, paddingBottom: insets.bottom + spacing.md }, style]}
        >
          <View style={styles.handle} />
          {title ? (
            <AppText variant="title" style={styles.title}>
              {title}
            </AppText>
          ) : null}
          {scroll ? (
            <ScrollView bounces={false} overScrollMode="never" showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" style={styles.body}>
              {children}
            </ScrollView>
          ) : (
            children
          )}
        </Animated.View>
      ) : null}
    </Modal>
  );
};

const styles = StyleSheet.create({
  scrim: { ...StyleSheet.absoluteFill, backgroundColor: 'rgba(0,0,0,0.6)' },
  sheet: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.xxl,
    borderTopRightRadius: radius.xxl,
    borderWidth: 1,
    borderBottomWidth: 0,
    borderColor: colors.border,
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.sm,
  },
  handle: { alignSelf: 'center', width: 40, height: 4, borderRadius: radius.pill, backgroundColor: colors.borderStrong, marginBottom: spacing.md },
  title: { marginBottom: spacing.sm, paddingHorizontal: spacing.xs },
  body: { flexGrow: 0, flexShrink: 1 },
});
