import { StyleSheet, View } from 'react-native';
import { router } from 'expo-router';
import { useBilling } from '@/api/hooks';
import { useT } from '@/i18n';
import { colors, FONT_CAP_TIGHT, layout, radius } from '@/theme';
import { AppText } from './AppText';
import { Icon } from './Icon';
import { PressableScale } from './PressableScale';

/** Gold pill with the balance (or "1 free video"). Opens Credits & plan. Nothing in builds without credits. */
export const CreditPill = () => {
  const t = useT().billing;
  const { data } = useBilling();
  if (!data) return null;
  const label = data.unlimited ? t.unlimited : data.freeVideo ? t.freeVideo : String(data.credits);
  const spoken = data.unlimited || data.freeVideo ? label : t.credits(data.credits);
  return (
    <PressableScale onPress={() => router.push('/credits')} hitSlop={layout.hitSlop} style={styles.pill} accessibilityRole="button" accessibilityLabel={t.pillA11y(spoken)}>
      <Icon name="bolt" size={15} color={colors.gold} strokeWidth={2.2} />
      <AppText variant="label" maxScale={FONT_CAP_TIGHT} numberOfLines={1} style={{ color: colors.gold }}>
        {label}
      </AppText>
    </PressableScale>
  );
};

/** One line above "Create video": what this video will use. */
export const CostLine = () => {
  const t = useT().billing;
  const { data } = useBilling();
  if (!data || data.unlimited) return null;
  const cost = data.prices.videoCredits;
  const text = data.freeVideo ? t.usesFree : data.canMakeVideo ? t.usesCredits(cost, data.credits) : t.short(cost, data.credits);
  return (
    <View style={styles.line}>
      <Icon name="bolt" size={13} color={colors.gold} strokeWidth={2.2} />
      <AppText variant="caption" color="textSecondary" style={{ flexShrink: 1 }}>
        {text}
      </AppText>
    </View>
  );
};

const styles = StyleSheet.create({
  pill: {
    minHeight: 36,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 12,
    borderRadius: radius.pill,
    backgroundColor: 'rgba(255,200,87,0.12)',
    borderWidth: 1,
    borderColor: 'rgba(255,200,87,0.35)',
  },
  line: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, marginBottom: 10 },
});
