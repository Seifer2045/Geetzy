import { Text, type TextProps } from 'react-native';
import { useAppLanguage } from '@/i18n';
import { localTextStyle } from '@/i18n/font';
import { colors, typography, type ColorToken, type TypographyVariant } from '@/theme';

type Props = TextProps & {
  variant?: TypographyVariant;
  color?: ColorToken;
  align?: 'left' | 'center' | 'right';
};

/** All app text goes through here. In Hindi it switches to the Devanagari font of the same weight (`localTextStyle`). */
export const AppText = ({ variant = 'body', color = 'text', align, style, ...rest }: Props) => {
  const lang = useAppLanguage();
  return (
    <Text
      {...rest}
      style={localTextStyle([typography[variant], { color: colors[color] }, align ? { textAlign: align } : null, style], lang)}
    />
  );
};
