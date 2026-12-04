import { StyleSheet, type StyleProp, type TextStyle } from 'react-native';
import { devanagariFonts, devanagariLineHeight, fonts } from '@/theme';
import { useAppLanguage, type AppLanguage } from './index';

/** The font family to use for `family` in this language (Hindi: Inter → Noto Sans Devanagari, same weight). */
export const fontFor = (family: string, lang: AppLanguage) => (lang === 'hi' ? (devanagariFonts[family] ?? family) : family);

/**
 * Hindi text style: Devanagari font of the same weight, no letter spacing (it breaks joined letters) and enough line
 * height for matras. English: the style unchanged.
 */
export const localTextStyle = (style: StyleProp<TextStyle>, lang: AppLanguage): StyleProp<TextStyle> => {
  if (lang !== 'hi') return style;
  const flat = StyleSheet.flatten(style) ?? {};
  const fontSize = flat.fontSize ?? 14;
  const minLine = Math.ceil(fontSize * devanagariLineHeight);
  return {
    ...flat,
    fontFamily: fontFor(flat.fontFamily ?? fonts.medium, lang),
    letterSpacing: 0,
    ...(flat.lineHeight !== undefined ? { lineHeight: Math.max(flat.lineHeight, minLine) } : null),
  };
};

/** For TextInputs (AppText does this by itself): `fontFamily: useFontFamily(fonts.medium)`. */
export const useFontFamily = (family: string) => fontFor(family, useAppLanguage());
