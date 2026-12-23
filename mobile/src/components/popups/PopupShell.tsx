import { Modal, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import Animated, { FadeIn, FadeOut, useReducedMotion } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Defs, Ellipse, RadialGradient, Stop } from 'react-native-svg';
import { useT } from '@/i18n';
import { colors, enterUp, exitDown, motion, radius, shadows, spacing } from '@/theme';
import { Icon } from '../Icon';
import { PressableScale } from '../PressableScale';

type Props = {
  /** Card on screen (false plays the exit animation; the Modal stays until the host removes it). */
  shown: boolean;
  /** Round button under the card. Undefined = no way to close (force update). */
  onClose?: () => void;
  /** Soft colour glow behind the card. */
  glow?: string;
  children: React.ReactNode;
  accessibilityLabel: string;
};

export const POPUP_WIDTH = 300;

/** The pop-up card's width on a screen this wide. */
export const popupCardWidth = (screenWidth: number) => Math.min(screenWidth - spacing.xxl * 2, POPUP_WIDTH + 40);

/**
 * The frame every admin pop-up uses (Desigma "Notifications v1" N4–N8): a centred card on a dark scrim, a soft colour glow
 * behind it, and the round close button BELOW the card (not on it, so it is never mistaken for part of the offer).
 * The scrim does not close the pop-up: only the close button or Android Back does (never for a force update).
 */
export const PopupShell = ({ shown, onClose, glow = colors.violet, children, accessibilityLabel }: Props) => {
  const t = useT();
  const reduceMotion = useReducedMotion();
  const { width, height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const cardWidth = popupCardWidth(width);
  // Room for the close button under the card; taller content scrolls inside the card (big font size, short phone).
  const cardMaxHeight = height - insets.top - insets.bottom - (onClose ? CLOSE + spacing.xxl : 0) - spacing.xxl * 2;

  return (
    <Modal visible transparent animationType="none" statusBarTranslucent navigationBarTranslucent onRequestClose={() => onClose?.()}>
      {/* Android: gestures inside a Modal (the scratch card) need their own root view. */}
      <GestureHandlerRootView style={styles.root}>
        {shown ? (
          <Animated.View
            entering={reduceMotion ? undefined : FadeIn.duration(motion.enterMs)}
            exiting={reduceMotion ? undefined : FadeOut.duration(motion.exitMs)}
            style={styles.scrim}
          />
        ) : null}
        <View style={[styles.center, { paddingTop: insets.top, paddingBottom: insets.bottom }]} pointerEvents="box-none">
          {shown ? (
            <Animated.View
              entering={reduceMotion ? undefined : enterUp(0)}
              exiting={reduceMotion ? undefined : exitDown}
              style={styles.column}
              accessibilityViewIsModal
            >
              <Svg width={cardWidth * 1.5} height={cardWidth * 1.7} style={styles.glow} pointerEvents="none">
                <Defs>
                  <RadialGradient id="popupGlow" cx="50%" cy="50%" rx="50%" ry="50%">
                    <Stop offset="0" stopColor={glow} stopOpacity={0.42} />
                    <Stop offset="1" stopColor={glow} stopOpacity={0} />
                  </RadialGradient>
                </Defs>
                <Ellipse cx="50%" cy="50%" rx="50%" ry="50%" fill="url(#popupGlow)" />
              </Svg>
              <View style={[styles.card, { width: cardWidth, maxHeight: cardMaxHeight }]} accessibilityLabel={accessibilityLabel}>
                <ScrollView bounces={false} overScrollMode="never" showsVerticalScrollIndicator={false} style={styles.scroll}>
                  {children}
                </ScrollView>
              </View>
              {onClose ? (
                <PressableScale
                  onPress={onClose}
                  haptic="light"
                  accessibilityRole="button"
                  accessibilityLabel={t.common.close}
                  style={styles.close}
                >
                  <Icon name="close" size={22} />
                </PressableScale>
              ) : null}
            </Animated.View>
          ) : null}
        </View>
      </GestureHandlerRootView>
    </Modal>
  );
};

const CLOSE = 52;

const styles = StyleSheet.create({
  root: { flex: 1 },
  scrim: { ...StyleSheet.absoluteFill, backgroundColor: 'rgba(6,5,10,0.82)' },
  center: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  column: { alignItems: 'center' },
  glow: { position: 'absolute', top: '-18%', alignSelf: 'center' },
  card: {
    backgroundColor: colors.surfaceRaised,
    borderRadius: radius.xxl + 4,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.12)',
    overflow: 'hidden',
    ...shadows.float,
  },
  scroll: { flexGrow: 0, flexShrink: 1 },
  close: {
    marginTop: spacing.xxl,
    width: CLOSE,
    height: CLOSE,
    borderRadius: CLOSE / 2,
    backgroundColor: colors.glassStrong,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },
});
