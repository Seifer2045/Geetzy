import { useContext } from 'react';
import { StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { colors, MAX_SHEET_W, radius, screenPadding } from '@/theme';
import { FooterHeightContext } from './Screen';

/**
 * Surface sheet pinned to the bottom (price + CTA). Inside `<Screen footer={…}>` it reports its real height, so the
 * screen reserves exactly that much space under its content (it grows with the font size and hint lines).
 */
export const StickyFooter = ({ children }: { children: React.ReactNode }) => {
  const insets = useSafeAreaInsets();
  const report = useContext(FooterHeightContext);
  return (
    <View
      onLayout={report ? (e) => report(e.nativeEvent.layout.height) : undefined}
      style={[styles.sheet, { paddingBottom: Math.max(insets.bottom, 12) + 10 }]}
    >
      <View style={styles.inner}>{children}</View>
    </View>
  );
};

/** Height a footer usually takes (fallback for screens that don't use `Screen`'s `footer`). */
export const STICKY_FOOTER_SPACE = 150;

const styles = StyleSheet.create({
  sheet: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.xxl,
    borderTopRightRadius: radius.xxl,
    borderTopWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: screenPadding,
    paddingTop: 14,
  },
  // Tablets: the buttons stay a comfortable width, centred.
  inner: { width: '100%', maxWidth: MAX_SHEET_W, alignSelf: 'center', gap: 12 },
});
