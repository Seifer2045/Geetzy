import { Text, type TextProps } from 'react-native';
import { useAppLanguage } from '@/i18n';
import { localTextStyle } from '@/i18n/font';
import { colors, FONT_CAP, typography, type ColorToken, type TypographyVariant } from '@/theme';

type Props = TextProps & {
  variant?: TypographyVariant;
  color?: ColorToken;
  align?: 'left' | 'center' | 'right';
  /**
   * Most this text may grow with the phone's font-size setting (default `FONT_CAP[variant]`: 1.3 for normal text,
   * 1.15 for titles). Use `FONT_CAP_TIGHT` (1.15) in buttons, chips, tabs, badges and pills.
   */
  maxScale?: number;
};

/** All app text goes through here. In Hindi it switches to the Devanagari font of the same weight (`localTextStyle`). */
export const AppText = ({ variant = 'body', color = 'text', align, style, maxScale, maxFontSizeMultiplier, ...rest }: Props) => {
  const lang = useAppLanguage();
  return (
    <Text
      {...rest}
      maxFontSizeMultiplier={maxFontSizeMultiplier ?? maxScale ?? FONT_CAP[variant]}
      style={localTextStyle([typography[variant], { color: colors[color] }, align ? { textAlign: align } : null, style], lang)}
    />
  );
};
