import { StyleSheet, View } from 'react-native';
import Animated from 'react-native-reanimated';
import type { Occasion } from '@/api/types';
import { useT } from '@/i18n';
import type { ForWhom } from '@/store/createFlow';
import { colors, enterUp, gradients, radius, spacing, stagger, useLayout } from '@/theme';
import { AppText } from './AppText';
import { BottomSheet } from './BottomSheet';
import { Icon, type IconName } from './Icon';
import { GradientFill } from './primitives';
import { PressableScale } from './PressableScale';

type Option = { value: ForWhom; title: string; hint: string; icon: IconName; colors: readonly [string, string, ...string[]] };

type Props = {
  visible: boolean;
  occasion: Occasion;
  value: ForWhom | null;
  onChoose: (who: ForWhom) => void;
  /** Back button. First time: leaves the screen. Later (switching): just closes. */
  onClose: () => void;
  /** First time the user must choose: tapping outside does nothing. */
  required?: boolean;
};

/** "Who is this video for?" — For me | Someone else, shown when the details screen opens. */
export const WhoForSheet = ({ visible, occasion, value, onChoose, onClose, required = false }: Props) => {
  const t = useT().details;
  // Narrow phone or big font size: the two cards stack (one row each) instead of two thin columns.
  const { isNarrow, isLargeText } = useLayout();
  const stack = isNarrow || isLargeText;
  // The "For me" hint follows the occasion, so it reads right in every category.
  const options: Option[] = [
    { value: 'me', title: t.forMe, hint: t.selfHint[occasion] ?? t.selfHint.birthday, icon: 'smile', colors: gradients.brand },
    { value: 'other', title: t.someoneElse, hint: t.otherHint, icon: 'heart', colors: [colors.violet, '#C04CF0'] },
  ];
  return (
    <BottomSheet visible={visible} onClose={onClose} dismissible={!required} maxHeightRatio={0.7}>
      <View style={styles.head}>
        <AppText variant="h3">{t.whoTitle}</AppText>
        <AppText variant="bodySm" color="muted">
          {t.whoSub}
        </AppText>
      </View>
      <View style={[styles.row, stack && styles.rowStack]} accessibilityRole="radiogroup">
        {options.map((o, i) => {
          const on = value === o.value;
          return (
            <Animated.View key={o.value} entering={enterUp(stagger(i + 1, 80))} style={stack ? undefined : { flex: 1 }}>
              <PressableScale
                onPress={() => onChoose(o.value)}
                haptic="selection"
                accessibilityRole="radio"
                accessibilityState={{ selected: on }}
                accessibilityLabel={`${o.title}. ${o.hint}`}
                style={[styles.card, stack && styles.cardStack, on && styles.cardOn]}
              >
                <GradientFill colors={o.colors} style={styles.icon}>
                  <Icon name={o.icon} size={20} strokeWidth={2.2} />
                </GradientFill>
                <View style={[{ gap: 4 }, stack && styles.textStack]}>
                  <AppText variant="title">{o.title}</AppText>
                  <AppText variant="caption" color="muted">
                    {o.hint}
                  </AppText>
                </View>
                {on ? (
                  <View style={styles.check}>
                    <Icon name="check" size={12} strokeWidth={3} />
                  </View>
                ) : null}
              </PressableScale>
            </Animated.View>
          );
        })}
      </View>
    </BottomSheet>
  );
};

const styles = StyleSheet.create({
  head: { gap: 4, paddingHorizontal: spacing.xs, marginBottom: spacing.lg },
  row: { flexDirection: 'row', gap: spacing.md, marginBottom: spacing.md },
  card: {
    minHeight: 156,
    padding: spacing.lg,
    gap: spacing.md,
    borderRadius: radius.xl,
    backgroundColor: colors.glass,
    borderWidth: 1,
    borderColor: colors.border,
  },
  rowStack: { flexDirection: 'column' },
  cardStack: { minHeight: 0, flexDirection: 'row', alignItems: 'center' },
  textStack: { flex: 1, paddingRight: 24 },
  cardOn: { borderColor: colors.pink, backgroundColor: 'rgba(255,77,141,0.08)' },
  icon: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  check: {
    position: 'absolute',
    top: 12,
    right: 12,
    width: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: colors.pink,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
