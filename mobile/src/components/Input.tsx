import { useState } from 'react';
import { StyleSheet, TextInput, View, type TextInputProps } from 'react-native';
import { useFontFamily } from '@/i18n/font';
import { colors, FONT_CAP_TEXT, fonts, radius } from '@/theme';
import { AppText } from './AppText';

type Props = TextInputProps & {
  label: string;
  prefix?: string;
  hint?: string;
  /** Text on the right of the label (e.g. a "0/40" counter). */
  labelRight?: string;
  /** 'sm' = 44 px field for dense forms. */
  size?: 'md' | 'sm';
};

export const Input = ({ label, prefix, hint, labelRight, size = 'md', style, onFocus, onBlur, ...rest }: Props) => {
  const [focused, setFocused] = useState(false);
  const sm = size === 'sm';
  const fontFamily = useFontFamily(fonts.medium);
  return (
    <View style={[styles.wrap, sm && styles.wrapSm]}>
      <View style={styles.labelRow}>
        <AppText variant="overline" color="muted" style={{ flex: 1 }}>
          {label}
        </AppText>
        {labelRight ? (
          <AppText variant="micro" color="faint" style={{ letterSpacing: 0 }}>
            {labelRight}
          </AppText>
        ) : null}
      </View>
      <View style={[styles.field, sm && styles.fieldSm, focused && styles.focused]}>
        {prefix ? (
          <AppText variant="body" color="textSecondary" style={styles.prefix} maxScale={1.15}>
            {prefix}
          </AppText>
        ) : null}
        <TextInput
          maxFontSizeMultiplier={FONT_CAP_TEXT}
          {...rest}
          accessibilityLabel={label}
          placeholderTextColor={colors.faint}
          selectionColor={colors.pink}
          onFocus={(e) => {
            setFocused(true);
            onFocus?.(e);
          }}
          onBlur={(e) => {
            setFocused(false);
            onBlur?.(e);
          }}
          style={[styles.input, { fontFamily }, sm && styles.inputSm, style]}
        />
      </View>
      {hint ? (
        <AppText variant="caption" color="muted">
          {hint}
        </AppText>
      ) : null}
    </View>
  );
};

const styles = StyleSheet.create({
  wrap: { gap: 8 },
  wrapSm: { gap: 6 },
  labelRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  fieldSm: { minHeight: 44, paddingVertical: 8, borderRadius: radius.md, paddingHorizontal: 14 },
  inputSm: { fontSize: 14 },
  field: {
    minHeight: 52,
    paddingVertical: 10,
    borderRadius: radius.lg - 2,
    backgroundColor: 'rgba(255,255,255,0.05)',
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 16,
    flexDirection: 'row',
    alignItems: 'center',
  },
  focused: { borderColor: 'rgba(255,77,141,0.6)', backgroundColor: 'rgba(255,77,141,0.06)' },
  prefix: { flexShrink: 0, marginRight: 10, paddingRight: 10, borderRightWidth: 1, borderRightColor: colors.border },
  input: { flex: 1, color: colors.text, fontFamily: fonts.medium, fontSize: 15, paddingVertical: 0 },
});
