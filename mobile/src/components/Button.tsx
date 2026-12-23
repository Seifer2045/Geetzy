import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { colors, FONT_CAP_TIGHT, gradients, layout, radius, shadows } from '@/theme';
import { AppText } from './AppText';
import { PressableScale } from './PressableScale';
import { BrandBars } from './brand/BrandLoader';

type Variant = 'primary' | 'glass' | 'light' | 'ghost';

type Props = {
  label: string;
  onPress?: () => void;
  variant?: Variant;
  icon?: React.ReactNode;
  /** Shown after the label (e.g. an arrow on "Next"); hidden while loading. */
  iconAfter?: React.ReactNode;
  loading?: boolean;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
  accessibilityLabel?: string;
  accessibilityHint?: string;
};

export const Button = ({ label, onPress, variant = 'primary', icon, iconAfter, loading, disabled, style, accessibilityLabel, accessibilityHint }: Props) => {
  const textColor = variant === 'light' ? colors.ink : colors.text;
  const content = (
    <View style={styles.row}>
      {loading ? <BrandBars color={textColor} /> : icon}
      <AppText variant="title" maxScale={FONT_CAP_TIGHT} numberOfLines={2} align="center" style={[styles.label, { color: textColor }]}>
        {label}
      </AppText>
      {loading ? null : iconAfter}
    </View>
  );

  return (
    <PressableScale
      onPress={onPress}
      disabled={disabled || loading}
      haptic={variant === 'primary' ? 'medium' : 'light'}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: Boolean(disabled), busy: Boolean(loading) }}
      style={[styles.base, variant === 'primary' && !disabled ? shadows.brandGlow : null, style]}
    >
      {variant === 'primary' ? (
        <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={styles.fill}>
          {content}
        </LinearGradient>
      ) : (
        <View style={[styles.fill, variantStyles[variant]]}>{content}</View>
      )}
    </PressableScale>
  );
};

const styles = StyleSheet.create({
  // minHeight (not height): a label that wraps at a big font size makes the button taller instead of spilling out.
  base: { minHeight: layout.buttonHeight, borderRadius: radius.lg, alignSelf: 'stretch' },
  fill: { flexGrow: 1, minHeight: layout.buttonHeight, borderRadius: radius.lg, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 20, paddingVertical: 10 },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10, maxWidth: '100%' },
  label: { fontSize: 16, flexShrink: 1 },
});

const variantStyles = StyleSheet.create({
  primary: {},
  glass: { backgroundColor: colors.glass, borderWidth: 1, borderColor: colors.border },
  light: { backgroundColor: colors.text },
  ghost: { backgroundColor: 'transparent' },
});
