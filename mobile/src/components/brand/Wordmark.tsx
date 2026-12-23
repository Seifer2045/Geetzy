import { Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { brand } from '@/config/brand';
import { colors, fonts } from '@/theme';
import { BrandMark } from './BrandMark';
import type { MarkVariant } from './geometry';

/**
 * The name as a logo: lowercase, Inter ExtraBold, tight tracking.
 * Plain RN Text on purpose: a logo never swaps to the Devanagari font (AppText does in Hindi) and never grows
 * with the phone's font size.
 */
export const Wordmark = ({ size = 28, color = colors.text }: { size?: number; color?: string }) => (
  <Text
    allowFontScaling={false}
    accessibilityLabel={brand.name}
    style={{ fontFamily: fonts.extrabold, fontSize: size, lineHeight: Math.round(size * 1.2), letterSpacing: -0.045 * size, color }}
  >
    {brand.name.toLowerCase()}
  </Text>
);

type LockupProps = {
  /** Height of the mark in px; the name is sized from it. */
  size?: number;
  /** Mark colours; on light backgrounds use `colorOnLight` (and an ink name). */
  variant?: MarkVariant;
  color?: string;
  style?: StyleProp<ViewStyle>;
};

/** Mark + name in a row, as on the Desigma "Logo lockups" board (gap = a quarter of the mark). */
export const BrandLockup = ({ size = 32, variant = 'color', color = colors.text, style }: LockupProps) => (
  <View
    accessible
    accessibilityRole="image"
    accessibilityLabel={brand.name}
    style={[{ flexDirection: 'row', alignItems: 'center', gap: Math.round(size * 0.25) }, style]}
  >
    <BrandMark size={size} variant={variant} />
    <Wordmark size={Math.round(size * 0.72)} color={color} />
  </View>
);
