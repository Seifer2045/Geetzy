import type { Ref } from 'react';
import { StyleSheet, View, type ScrollViewProps, type ViewStyle } from 'react-native';
import { KeyboardAvoidingView, KeyboardAwareScrollView, type KeyboardAwareScrollViewRef } from 'react-native-keyboard-controller';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { colors } from '@/theme';
import { GlowBackground } from './GlowBackground';

type Props = {
  children: React.ReactNode;
  scroll?: boolean;
  glow?: 'default' | 'top' | 'violet' | 'center' | false;
  /** Extra bottom padding, e.g. for a sticky footer or the tab bar. */
  bottomInset?: number;
  contentStyle?: ViewStyle;
  footer?: React.ReactNode;
  scrollProps?: ScrollViewProps;
  /** The scroll view, e.g. to scroll a section into view. */
  scrollRef?: Ref<KeyboardAwareScrollViewRef>;
  /** Drawn behind the content, above the glow (e.g. a full-screen Lottie). Must not take touches. */
  background?: React.ReactNode;
};

export const Screen = ({ children, scroll = true, glow = 'default', bottomInset = 24, contentStyle, footer, scrollProps, scrollRef, background }: Props) => {
  const insets = useSafeAreaInsets();
  const padding = { paddingTop: insets.top + 8, paddingBottom: insets.bottom + bottomInset };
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
          contentContainerStyle={[padding, contentStyle]}
        >
          {children}
        </KeyboardAwareScrollView>
      ) : (
        // Fixed screens (e.g. phone login): the bottom button moves up with the keyboard.
        <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
          <View style={[{ flex: 1 }, padding, contentStyle]}>{children}</View>
        </KeyboardAvoidingView>
      )}
      {footer}
    </View>
  );
};

/** Space kept between the focused input and the top of the keyboard. */
const KEYBOARD_GAP = 32;

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
});
