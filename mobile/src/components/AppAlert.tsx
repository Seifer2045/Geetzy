import { useEffect, useRef, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import Animated, { FadeIn, FadeOut, useReducedMotion } from 'react-native-reanimated';
import { LinearGradient } from 'expo-linear-gradient';
import { create } from 'zustand';
import { getT, useT } from '@/i18n';
import { colors, enterUp, exitDown, gradients, motion, radius, shadows, spacing } from '@/theme';
import { AppText } from './AppText';
import { Icon, type IconName } from './Icon';
import { PressableScale } from './PressableScale';

/** Same shape as React Native's AlertButton, so screens switch with no other changes. */
export type AlertButton = { text: string; style?: 'default' | 'cancel' | 'destructive'; onPress?: () => void };

/** info = neutral note, success = done, warning = needs attention, error = something failed, danger = confirm a destructive action. */
export type AlertTone = 'info' | 'success' | 'warning' | 'error' | 'danger';

type AlertOptions = {
  tone?: AlertTone;
  /** Tapping outside / Android back closes it (runs the cancel button). Default: true. */
  cancelable?: boolean;
};

type AlertRequest = {
  id: number;
  title: string;
  message?: string;
  buttons: AlertButton[];
  tone: AlertTone;
  cancelable: boolean;
};

type AlertStore = { queue: AlertRequest[]; push: (a: AlertRequest) => void; shift: () => void };

const useAlertStore = create<AlertStore>((set) => ({
  queue: [],
  push: (a) => set((s) => ({ queue: [...s.queue, a] })),
  shift: () => set((s) => ({ queue: s.queue.slice(1) })),
}));

let nextId = 1;

/**
 * App-styled replacement for `Alert.alert` (same arguments, plus an optional tone). Works from anywhere, also outside React
 * (hooks, callbacks). Alerts shown while one is open wait in a queue.
 */
export const showAlert = (title: string, message?: string, buttons?: AlertButton[], options: AlertOptions = {}) => {
  // default button text in the language chosen when the alert is shown (this may run outside React)
  const list = buttons?.length ? buttons : [{ text: getT().common.ok }];
  const tone = options.tone ?? (list.some((b) => b.style === 'destructive') ? 'danger' : 'info');
  useAlertStore.getState().push({ id: nextId++, title, message, buttons: list, tone, cancelable: options.cancelable ?? true });
};

const TONES: Record<AlertTone, { icon: IconName; color: string }> = {
  info: { icon: 'info', color: colors.pink },
  success: { icon: 'check', color: colors.success },
  warning: { icon: 'warning', color: colors.gold },
  error: { icon: 'alertCircle', color: colors.danger },
  danger: { icon: 'trash', color: colors.danger },
};

/** '#RRGGBB' + alpha -> 'rgba(...)' (for the soft tone glow, ring and badge). */
const tint = (hex: string, alpha: number) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`;
};

type Kind = 'primary' | 'secondary' | 'destructive' | 'cancel';

/** One main action = brand gradient; several actions (an action list) = glass rows so nothing shouts. */
const kindOf = (b: AlertButton, actions: number): Kind =>
  b.style === 'cancel' ? 'cancel' : b.style === 'destructive' ? 'destructive' : actions > 1 ? 'secondary' : 'primary';

const AlertAction = ({ button, kind, onPress, flex }: { button: AlertButton; kind: Kind; onPress: () => void; flex: boolean }) => {
  const label = (
    <AppText variant="title" color={kind === 'cancel' ? 'textSecondary' : 'text'} style={styles.actionText} numberOfLines={2} align="center" maxScale={1.15}>
      {button.text}
    </AppText>
  );
  return (
    <PressableScale
      onPress={onPress}
      haptic={kind === 'primary' || kind === 'destructive' ? 'medium' : 'light'}
      accessibilityRole="button"
      accessibilityLabel={button.text}
      style={[styles.action, flex && styles.actionFlex, kind === 'primary' ? shadows.brandGlow : null]}
    >
      {kind === 'primary' ? (
        <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={styles.actionFill}>
          {label}
        </LinearGradient>
      ) : (
        <View style={[styles.actionFill, kindStyles[kind]]}>{label}</View>
      )}
    </PressableScale>
  );
};

/** Mount once at the app root. Shows the alerts from `showAlert`, one at a time. */
export const AlertHost = () => {
  const t = useT();
  const current = useAlertStore((s) => s.queue[0]);
  const shift = useAlertStore((s) => s.shift);
  const [shown, setShown] = useState(false); // card on screen (goes first, so its exit animation can play)
  const closing = useRef(false);
  const reduceMotion = useReducedMotion();
  const { width, height, fontScale } = useWindowDimensions();

  useEffect(() => {
    if (!current) return;
    closing.current = false;
    setShown(true);
  }, [current?.id]);

  const close = (after?: () => void) => {
    if (closing.current) return;
    closing.current = true;
    setShown(false);
    // The action runs after the card has left, so a navigation or a next alert does not fight the exit animation.
    setTimeout(() => {
      shift();
      after?.();
    }, reduceMotion ? 0 : motion.exitMs);
  };

  if (!current) return null;

  const tone = TONES[current.tone];
  const cancel = current.buttons.find((b) => b.style === 'cancel');
  const actions = current.buttons.filter((b) => b.style !== 'cancel').length;
  // Two buttons sit side by side (cancel on the left); one or three+ are stacked (cancel last). A narrow phone or a
  // big font size stacks two as well, so their labels are never cut off.
  const row = current.buttons.length === 2 && width >= 360 && fontScale <= 1.2;
  const ordered = row
    ? [...current.buttons].sort((a, b) => Number(b.style === 'cancel') - Number(a.style === 'cancel'))
    : [...current.buttons].sort((a, b) => Number(a.style === 'cancel') - Number(b.style === 'cancel'));
  const dismiss = () => {
    if (!current.cancelable) return;
    // No cancel button and more than one action: the user must choose (like the system alert).
    if (!cancel && current.buttons.length > 1) return;
    close(cancel?.onPress ?? (current.buttons.length === 1 ? current.buttons[0]?.onPress : undefined));
  };

  return (
    <Modal visible transparent animationType="none" statusBarTranslucent navigationBarTranslucent onRequestClose={dismiss}>
      {shown ? (
        <Animated.View
          entering={reduceMotion ? undefined : FadeIn.duration(motion.enterMs)}
          exiting={reduceMotion ? undefined : FadeOut.duration(motion.exitMs)}
          style={styles.scrim}
        >
          <Pressable style={StyleSheet.absoluteFill} onPress={dismiss} accessibilityLabel={t.common.close} />
        </Animated.View>
      ) : null}
      <View style={styles.center} pointerEvents="box-none">
        {shown ? (
          <Animated.View
            key={current.id}
            entering={reduceMotion ? undefined : enterUp(0)}
            exiting={reduceMotion ? undefined : exitDown}
            style={[styles.card, { width: Math.min(width - spacing.xxl * 2, 360), maxHeight: height - spacing.xxl * 4 }]}
            accessibilityRole="alert"
            accessibilityViewIsModal
          >
            <LinearGradient
              colors={[tint(tone.color, 0.16), tint(tone.color, 0)]}
              start={{ x: 0.5, y: 0 }}
              end={{ x: 0.5, y: 1 }}
              style={styles.glow}
              pointerEvents="none"
            />
            <View style={[styles.badgeRing, { borderColor: tint(tone.color, 0.18) }]}>
              <View style={[styles.badge, { backgroundColor: tint(tone.color, 0.14), borderColor: tint(tone.color, 0.35) }]}>
                <Icon name={tone.icon} size={26} color={tone.color} strokeWidth={2.2} />
              </View>
            </View>

            <AppText variant="h3" align="center" accessibilityRole="header">
              {current.title}
            </AppText>
            {current.message ? (
              <ScrollView style={{ maxHeight: height * 0.35 }} contentContainerStyle={styles.messageWrap} bounces={false}>
                <AppText variant="bodyRegular" color="textSecondary" align="center">
                  {current.message}
                </AppText>
              </ScrollView>
            ) : null}

            <View style={[styles.actions, row && styles.actionsRow]}>
              {ordered.map((b, i) => (
                <AlertAction key={`${b.text}-${i}`} button={b} kind={kindOf(b, actions)} flex={row} onPress={() => close(b.onPress)} />
              ))}
            </View>
          </Animated.View>
        ) : null}
      </View>
    </Modal>
  );
};

const BADGE = 60;

const styles = StyleSheet.create({
  scrim: { ...StyleSheet.absoluteFill, backgroundColor: 'rgba(0,0,0,0.65)' },
  center: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  card: {
    backgroundColor: colors.surfaceRaised,
    borderRadius: radius.xxl,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: spacing.xxl,
    paddingTop: spacing.xxl + spacing.xs,
    paddingBottom: spacing.xxl,
    alignItems: 'center',
    overflow: 'hidden',
    ...shadows.float,
  },
  glow: { position: 'absolute', top: 0, left: 0, right: 0, height: 140 },
  badgeRing: {
    width: BADGE + 14,
    height: BADGE + 14,
    borderRadius: radius.pill,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.lg,
  },
  badge: {
    width: BADGE,
    height: BADGE,
    borderRadius: radius.pill,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  messageWrap: { paddingTop: spacing.sm },
  actions: { alignSelf: 'stretch', gap: spacing.sm + 2, marginTop: spacing.xxl },
  actionsRow: { flexDirection: 'row' },
  action: { minHeight: 50, borderRadius: radius.lg },
  actionFlex: { flex: 1 },
  actionFill: { flexGrow: 1, minHeight: 50, paddingVertical: spacing.sm, borderRadius: radius.lg, alignItems: 'center', justifyContent: 'center', paddingHorizontal: spacing.lg },
  actionText: { fontSize: 15 },
});

const kindStyles = StyleSheet.create({
  primary: {},
  secondary: { backgroundColor: colors.glassStrong, borderWidth: 1, borderColor: colors.border },
  destructive: { backgroundColor: colors.danger },
  cancel: { backgroundColor: colors.glass, borderWidth: 1, borderColor: colors.border },
});
