import { useRef, useState } from 'react';
import { StyleSheet, TextInput, type TextInputInstance, View } from 'react-native';
import { router } from 'expo-router';
import Animated from 'react-native-reanimated';
import { AppText, Button, Input, Screen, TopBar } from '@/components';
import { isTestPhone } from '@/auth/phone';
import { useT } from '@/i18n';
import { useAuthStore } from '@/store/auth';
import { colors, enterUp, exitUp, FONT_CAP_TEXT, fonts, radius, screenPadding, useLayout } from '@/theme';

const OTP_LENGTH = 6;

/** Phone sign-in: only the test number works until there is an SMS provider (see auth/phone.ts). */
export default function PhoneLogin() {
  const signInWithPhone = useAuthStore((s) => s.signInWithPhone);
  const t = useT().auth;
  // Six boxes always fit the row (narrow phones): at most 48 wide.
  const otpBoxW = Math.min(48, Math.floor((useLayout().contentWidth - screenPadding * 2 - 6 * 5) / 6));
  const [phone, setPhone] = useState('');
  const [step, setStep] = useState<'phone' | 'otp'>('phone');
  const [otp, setOtp] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const otpRef = useRef<TextInputInstance>(null);

  const validPhone = /^[6-9]\d{9}$/.test(phone);

  const sendOtp = () => {
    // Any other number is declined here (the server refuses it too). No SMS is sent: the test code is fixed.
    if (!isTestPhone(phone)) {
      setError(t.phoneNotAllowed);
      return;
    }
    setError(null);
    setStep('otp');
    setTimeout(() => otpRef.current?.focus(), 350);
  };

  const verify = async () => {
    setLoading(true);
    setError(null);
    try {
      await signInWithPhone(phone, otp);
      router.replace('/(tabs)');
    } catch (e) {
      setError(e instanceof Error && e.message ? e.message : t.signInFailed);
      setOtp('');
      otpRef.current?.focus();
    } finally {
      setLoading(false);
    }
  };

  const back = () => {
    setError(null);
    if (step === 'otp') {
      setOtp('');
      setStep('phone');
    } else router.back();
  };

  return (
    <Screen glow="top" scroll={false}>
      <TopBar title="" onBack={back} />
      <View style={styles.body}>
        {step === 'phone' ? (
          <Animated.View key="phone" entering={enterUp(0)} exiting={exitUp} style={{ gap: 24 }}>
            <View style={{ gap: 8 }}>
              <AppText variant="h1">{t.phoneTitle}</AppText>
              <AppText variant="bodySm" color="muted">
                {t.phoneHint}
              </AppText>
            </View>
            <Input
              label={t.mobileNumber}
              prefix="+91"
              keyboardType="number-pad"
              maxLength={10}
              value={phone}
              onChangeText={(v) => {
                setPhone(v.replace(/\D/g, ''));
                setError(null);
              }}
              placeholder="98765 43210"
              autoFocus
            />
          </Animated.View>
        ) : (
          <Animated.View key="otp" entering={enterUp(0)} exiting={exitUp} style={{ gap: 24 }}>
            <View style={{ gap: 8 }}>
              <AppText variant="h1">{t.codeTitle}</AppText>
              <AppText variant="bodySm" color="muted">
                {t.codeHint(phone)}
              </AppText>
            </View>
            <View>
              <TextInput
                ref={otpRef}
                value={otp}
                onChangeText={(v) => {
                  setOtp(v.replace(/\D/g, '').slice(0, OTP_LENGTH));
                  setError(null);
                }}
                keyboardType="number-pad"
                maxFontSizeMultiplier={FONT_CAP_TEXT}
                maxLength={OTP_LENGTH}
                style={styles.hiddenInput}
                accessibilityLabel={t.otpLabel}
                textContentType="oneTimeCode"
                autoComplete="sms-otp"
              />
              <View style={styles.otpRow} pointerEvents="none">
                {Array.from({ length: OTP_LENGTH }, (_, i) => {
                  const ch = otp[i];
                  const active = i === otp.length;
                  return (
                    <View key={i} style={[styles.otpBox, { width: otpBoxW }, active && styles.otpActive, ch ? styles.otpFilled : null]}>
                      <AppText variant="h3" style={{ fontFamily: fonts.bold }}>
                        {ch ?? ''}
                      </AppText>
                    </View>
                  );
                })}
              </View>
            </View>
          </Animated.View>
        )}
        {error ? (
          <AppText variant="bodySm" color="danger" style={styles.error} accessibilityLiveRegion="polite">
            {error}
          </AppText>
        ) : null}
        <View style={{ flex: 1, minHeight: 24 }} />
        {step === 'phone' ? (
          <Button label={t.sendCode} disabled={!validPhone} loading={loading} onPress={sendOtp} />
        ) : (
          <Button label={t.verify} disabled={otp.length < OTP_LENGTH} loading={loading} onPress={verify} />
        )}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: { flexGrow: 1, paddingHorizontal: screenPadding, paddingTop: 12 },
  hiddenInput: { position: 'absolute', width: '100%', height: 56, opacity: 0.01, zIndex: 2 },
  otpRow: { flexDirection: 'row', justifyContent: 'space-between', gap: 6 },
  otpBox: {
    minHeight: 56,
    borderRadius: radius.md + 2,
    backgroundColor: colors.glassSoft,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  otpActive: { borderColor: colors.pink, backgroundColor: 'rgba(255,77,141,0.06)' },
  otpFilled: { borderColor: colors.borderStrong },
  error: { marginTop: 16 },
});
