import { StyleSheet, View } from 'react-native';
import { router } from 'expo-router';
import { useT } from '@/i18n';
import { colors, FONT_CAP_TIGHT, screenPadding } from '@/theme';
import { AppText } from './AppText';
import { GradientFill, IconButton } from './primitives';

type Props = {
  title: string;
  /** 1–4: create-flow progress pills */
  step?: number;
  totalSteps?: number;
  right?: React.ReactNode;
  onBack?: () => void;
};

export const TopBar = ({ title, step, totalSteps = 4, right, onBack }: Props) => {
  const t = useT();
  return (
    <View style={styles.bar}>
      <IconButton icon="back" label={t.common.goBack} size={40} onPress={onBack ?? (() => router.back())} />
      <AppText variant="title" numberOfLines={1} maxScale={FONT_CAP_TIGHT} style={styles.title}>
        {title}
      </AppText>
      {right ? <View style={styles.right}>{right}</View> : null}
      {step ? (
        <View style={styles.pills} accessibilityLabel={t.common.stepOf(step, totalSteps)}>
          {Array.from({ length: totalSteps }, (_, i) =>
            i < step ? (
              <GradientFill key={i} style={[styles.pill, i === step - 1 && styles.pillActive]} />
            ) : (
              <View key={i} style={[styles.pill, { backgroundColor: 'rgba(255,255,255,0.18)' }]} />
            ),
          )}
        </View>
      ) : null}
    </View>
  );
};

const styles = StyleSheet.create({
  bar: { minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: 14, paddingHorizontal: screenPadding },
  title: { flex: 1, color: colors.text },
  right: { flexShrink: 0, maxWidth: '50%' },
  pills: { flexShrink: 0, flexDirection: 'row', alignItems: 'center', gap: 4 },
  pill: { width: 6, height: 6, borderRadius: 3 },
  pillActive: { width: 18 },
});
