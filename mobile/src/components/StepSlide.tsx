import type { ReactNode } from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import Animated, { useReducedMotion, type SharedValue } from 'react-native-reanimated';
import { colors, fonts, radius, slideInX, slideOutX, spacing } from '@/theme';
import { AppText } from './AppText';

type Props = {
  /** Slide direction, shared with the screen: +1 = next (in from the right), -1 = back (in from the left). */
  dir: SharedValue<number>;
  /** Small line above the title, e.g. "Step 2 of 4". */
  eyebrow?: string;
  title: string;
  /** One short line under the title. */
  helper?: string;
  /** Dimmed and not tappable (e.g. while the song is being made). */
  busy?: boolean;
  children?: ReactNode;
};

/**
 * One step of a guided flow, shown alone. Give it a new `key` for each step: the old card slides out
 * and the new one slides in from the screen edge (see `slideInX` / `slideOutX`).
 */
export const StepSlide = ({ dir, eyebrow, title, helper, busy = false, children }: Props) => {
  const { width } = useWindowDimensions();
  const reduce = useReducedMotion();
  return (
    <Animated.View
      entering={slideInX(dir, width, reduce)}
      exiting={slideOutX(dir, width, reduce)}
      style={[styles.card, busy && styles.busy]}
      pointerEvents={busy ? 'none' : 'auto'}
    >
      <View style={styles.head}>
        {eyebrow ? (
          <AppText variant="caption" color="muted">
            {eyebrow}
          </AppText>
        ) : null}
        <AppText variant="h3" style={styles.title} accessibilityRole="header">
          {title}
        </AppText>
        {helper ? (
          <AppText variant="bodySm" color="textSecondary">
            {helper}
          </AppText>
        ) : null}
      </View>
      {children}
    </Animated.View>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: spacing.lg,
    padding: spacing.md + 4,
    borderRadius: radius.xl,
    backgroundColor: colors.glass,
    borderWidth: 1,
    borderColor: colors.border,
  },
  busy: { opacity: 0.5 },
  head: { gap: 4 },
  // Display face (Baloo 2) so the step reads as a heading, not another Inter label.
  title: { fontFamily: fonts.displayHeavy, fontSize: 24, lineHeight: 28, includeFontPadding: false },
});
