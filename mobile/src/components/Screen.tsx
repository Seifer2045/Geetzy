import { createContext, useCallback, useState, type Ref } from 'react';
import { ScrollView, StyleSheet, View, type ScrollViewProps, type StyleProp, type ViewStyle } from 'react-native';
import { KeyboardAvoidingView, KeyboardAwareScrollView, type KeyboardAwareScrollViewRef } from 'react-native-keyboard-controller';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { colors, MAX_CONTENT_W } from '@/theme';
import { GlowBackground } from './GlowBackground';

type Props = {
  children: React.ReactNode;
  scroll?: boolean;
  /**
   * (with the default `scroll`) Fit first, scroll only if needed: the content fills the screen (a `flex: 1` spacer pushes the button to the
   * bottom) and only scrolls when it is taller than the screen (short phone, big font size).
   */
  fit?: boolean;
  glow?: 'default' | 'top' | 'violet' | 'center' | false;
  /** Extra bottom padding, e.g. for the tab bar. A `StickyFooter` in `footer` reserves its own measured height. */
  bottomInset?: number;
  contentStyle?: StyleProp<ViewStyle>;
  footer?: React.ReactNode;
  scrollProps?: ScrollViewProps;
  /** The scroll view, e.g. to scroll a section into view. */
  scrollRef?: Ref<KeyboardAwareScrollViewRef>;
  /** Drawn behind the content, above the glow (e.g. a full-screen Lottie). Must not take touches. */
  background?: React.ReactNode;
  /** Widest the content column gets (tablets / open foldables centre it). Default `MAX_CONTENT_W`. */
  maxWidth?: number;
};

/** A `StickyFooter` reports its real height here, so the content above it can always scroll clear of it. */
export const FooterHeightContext = createContext<((height: number) => void) | null>(null);

/** Space reserved for a sticky footer before it has been measured (first frame). */
const FOOTER_FALLBACK = 150;
/** Gap between the last content and the top of a sticky footer. */
const FOOTER_GAP = 16;

export const Screen = ({
  children,
  scroll = true,
  fit = false,
  glow = 'default',
  bottomInset = 24,
  contentStyle,
  footer,
  scrollProps,
  scrollRef,
  background,
  maxWidth = MAX_CONTENT_W,
}: Props) => {
  const insets = useSafeAreaInsets();
  const [footerHeight, setFooterHeight] = useState(0);
  const onFooterHeight = useCallback((h: number) => setFooterHeight((old) => (Math.abs(old - h) < 1 ? old : h)), []);
  const footerSpace = footer ? (footerHeight || FOOTER_FALLBACK) + FOOTER_GAP : 0;
  const padding = {
    paddingTop: insets.top + 8,
    paddingBottom: Math.max(insets.bottom + bottomInset, footerSpace),
  };
  const column: ViewStyle = { width: '100%', maxWidth, alignSelf: 'center' };
  return (
    <View style={styles.root}>
      {glow ? <GlowBackground variant={glow} /> : null}
      {background}
      {scroll ? (
        // Scrolls the focused input above the keyboard (Android is edge-to-edge, so the window no longer resizes).
        <KeyboardAwareScrollView
          ref={scrollRef}
          bottomOffset={KEYBOARD_GAP}
          showsVerticalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
          {...scrollProps}
          contentContainerStyle={[column, padding, fit && styles.fit, contentStyle]}
        >
          {children}
        </KeyboardAwareScrollView>
      ) : (
        // Fixed screens (phone login, making): the bottom button moves up with the keyboard. The content fills the
        // screen and only scrolls when it does not fit (short phone, big font size, keyboard open) instead of clipping.
        <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
          <ScrollView
            bounces={false}
            overScrollMode="never"
            showsVerticalScrollIndicator={false}
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={[styles.fit, column, padding, contentStyle]}
          >
            {children}
          </ScrollView>
        </KeyboardAvoidingView>
      )}
      {footer ? <FooterHeightContext.Provider value={onFooterHeight}>{footer}</FooterHeightContext.Provider> : null}
    </View>
  );
};

/** Space kept between the focused input and the top of the keyboard. */
const KEYBOARD_GAP = 32;

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  fit: { flexGrow: 1 },
});
