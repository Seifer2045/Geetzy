import { useState } from 'react';
import { FlatList, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { useT } from '@/i18n';
import { colors, fonts, radius, scaledSize, spacing, useLayout } from '@/theme';
import { AppText } from './AppText';
import { BottomSheet } from './BottomSheet';
import { Icon } from './Icon';
import { PressableScale } from './PressableScale';

export type SelectOption<T extends string | number> = { label: string; value: T };

type Props<T extends string | number> = {
  label: string;
  /** Title of the bottom sheet (defaults to the label). */
  title?: string;
  placeholder?: string;
  value: T | null;
  options: SelectOption<T>[];
  onChange: (value: T) => void;
  style?: StyleProp<ViewStyle>;
};

/** Option row height at normal font size; grows with the font (it stays fixed per render, so getItemLayout is right). */
const ROW_BASE_H = 50;

/**
 * Dropdown field in the same glass style as Input. Tap -> bottom sheet with the options (current one ticked, scrolled into view).
 */
export const Select = <T extends string | number>({ label, title, placeholder, value, options, onChange, style }: Props<T>) => {
  const t = useT();
  const [open, setOpen] = useState(false);
  const selected = options.find((o) => o.value === value);
  const selectedIndex = Math.max(0, options.findIndex((o) => o.value === value));
  const close = () => setOpen(false);
  const ROW_H = scaledSize(ROW_BASE_H, useLayout().fontScale, 1.3);

  return (
    <View style={[styles.wrap, style]}>
      <AppText variant="overline" color="muted">
        {label}
      </AppText>
      <PressableScale
        onPress={() => setOpen(true)}
        style={[styles.field, open && styles.focused]}
        accessibilityRole="button"
        accessibilityLabel={`${label}: ${selected ? selected.label : t.common.notChosen}`}
      >
        <AppText variant="body" color={selected ? 'text' : 'faint'} numberOfLines={1} style={{ flex: 1 }}>
          {selected ? selected.label : (placeholder ?? t.common.select)}
        </AppText>
        <Icon name="chevronDown" size={18} color={colors.muted} />
      </PressableScale>

      <BottomSheet visible={open} onClose={close} title={title ?? label} scroll={false}>
        <FlatList
          data={options}
          keyExtractor={(o) => String(o.value)}
          initialScrollIndex={selectedIndex > 3 ? selectedIndex - 2 : 0}
          getItemLayout={(_, i) => ({ length: ROW_H, offset: ROW_H * i, index: i })}
          showsVerticalScrollIndicator={false}
          renderItem={({ item }) => {
            const on = item.value === value;
            return (
              <PressableScale
                haptic="selection"
                onPress={() => {
                  onChange(item.value);
                  close();
                }}
                style={[styles.row, { height: ROW_H }, on && styles.rowOn]}
                accessibilityRole="button"
                accessibilityState={{ selected: on }}
              >
                <AppText variant="body" color={on ? 'text' : 'textSecondary'} numberOfLines={1} style={[styles.rowText, on ? styles.rowOnText : undefined]}>
                  {item.label}
                </AppText>
                {on ? <Icon name="check" size={18} color={colors.pink} strokeWidth={2.4} /> : null}
              </PressableScale>
            );
          }}
        />
      </BottomSheet>
    </View>
  );
};

const styles = StyleSheet.create({
  wrap: { gap: 8 },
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
    gap: spacing.sm,
  },
  focused: { borderColor: 'rgba(255,77,141,0.6)', backgroundColor: 'rgba(255,77,141,0.06)' },
  row: {
    borderRadius: radius.md,
    paddingHorizontal: spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  rowOn: { backgroundColor: 'rgba(255,77,141,0.12)' },
  rowText: { flex: 1 },
  rowOnText: { fontFamily: fonts.semibold },
});
