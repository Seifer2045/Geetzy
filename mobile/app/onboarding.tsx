import { useEffect, useRef, useState } from 'react';
import { BackHandler, StyleSheet, View } from 'react-native';
import { Redirect, router } from 'expo-router';
import Animated, { FadeIn, FadeOut } from 'react-native-reanimated';
import type { KeyboardAwareScrollViewRef } from 'react-native-keyboard-controller';
import { useCompleteOnboarding, useMe } from '@/api/hooks';
import {
  AppText,
  BirthdayPicker,
  Button,
  GlassCard,
  Icon,
  Input,
  LanguageChoice,
  LogoMark,
  Lottie,
  PressableScale,
  Screen,
  showAlert,
  STICKY_FOOTER_SPACE,
  StickyFooter,
} from '@/components';
import { brand } from '@/config/brand';
import { useAppLanguage, useT } from '@/i18n';
import { useAuthStore } from '@/store/auth';
import { colors, enterUp, fonts, spacing, stagger } from '@/theme';

type Dob = { day: number; month: number; year: number };
const NAME_MAX = 40;
const pad = (n: number) => String(n).padStart(2, '0');
const parseDob = (iso?: string | null): Dob | null => {
  const [y, m, d] = (iso ?? '').split('-').map(Number);
  return y && m && d ? { day: d, month: m, year: y } : null;
};

/**
 * Right after login, once per user (existing users too): confirm the name, give the date of birth, then the
 * language card slides in on the same screen. No skip, no age check. Background: the "rising song" Lottie.
 */
export default function Onboarding() {
  const t = useT();
  const to = t.onboarding;
  const lang = useAppLanguage();
  const user = useAuthStore((s) => s.user);
  const signOut = useAuthStore((s) => s.signOut);
  const me = useMe();
  const complete = useCompleteOnboarding();
  const scrollRef = useRef<KeyboardAwareScrollViewRef>(null);

  // null = not typed yet: shows the name we already know (Google / profile).
  const [typed, setTyped] = useState<string | null>(null);
  const [picked, setPicked] = useState<Dob | null>(null);
  const known = (me.data?.name || user?.name || '').trim().slice(0, NAME_MAX);
  const name = typed ?? known;
  const dob = picked ?? parseDob(me.data?.birthDate);
  const clean = name.trim().replace(/\s+/g, ' ');
  const first = clean.split(' ')[0] ?? '';

  const missing = !clean ? to.missingName : !dob ? to.missingDob : null;
  // The language card stays once it has appeared (no jumping when the name is edited later).
  const [revealed, setRevealed] = useState(false);
  useEffect(() => {
    if (missing || revealed) return;
    setRevealed(true);
    const id = setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 320);
    return () => clearTimeout(id);
  }, [missing, revealed]);

  // Android Back does nothing here: the screen must be finished (or "Log out").
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => true);
    return () => sub.remove();
  }, []);

  if (!user) return <Redirect href="/(auth)/login" />;

  const submit = () => {
    if (missing || !dob || complete.isPending) return;
    complete.mutate(
      { name: clean, birthDate: `${dob.year}-${pad(dob.month)}-${pad(dob.day)}`, appLanguage: lang },
      {
        onSuccess: () => router.replace('/(tabs)'),
        onError: () => showAlert(to.saveFailedTitle, to.saveFailed, undefined, { tone: 'error' }),
      },
    );
  };

  const logOut = async () => {
    await signOut();
    router.replace('/(auth)/login');
  };

  return (
    <Screen
      glow="default"
      scrollRef={scrollRef}
      bottomInset={STICKY_FOOTER_SPACE + (missing ? 26 : 0)}
      contentStyle={styles.content}
      background={
        <View pointerEvents="none" style={[StyleSheet.absoluteFill, styles.scene]}>
          <Lottie name="onboarding" resizeMode="cover" style={StyleSheet.absoluteFill} />
        </View>
      }
      footer={
        <StickyFooter>
          {missing ? (
            <Animated.View key={missing} entering={FadeIn.duration(200)} exiting={FadeOut.duration(150)} style={styles.hint}>
              <Icon name="info" size={13} color={colors.muted} />
              <AppText variant="caption" color="muted" accessibilityLiveRegion="polite">
                {to.toContinue(missing)}
              </AppText>
            </Animated.View>
          ) : null}
          <Button
            label={missing ? to.continue : to.start}
            icon={missing ? undefined : <Icon name="sparkle" size={18} />}
            accessibilityHint={missing ?? undefined}
            disabled={Boolean(missing)}
            loading={complete.isPending}
            onPress={submit}
          />
        </StickyFooter>
      }
    >
      <Animated.View entering={enterUp(stagger(0))} style={styles.top}>
        <View style={styles.brand}>
          <LogoMark size={30} />
          <AppText variant="title" style={{ fontFamily: fonts.bold }}>
            {brand.name}
          </AppText>
        </View>
        <PressableScale onPress={logOut} hitSlop={10} accessibilityRole="button" accessibilityLabel={`${to.notYou} ${to.logOut}`}>
          <AppText variant="caption" color="muted">
            {to.notYou}{' '}
            <AppText variant="caption" style={{ color: colors.pinkSoft, fontFamily: fonts.semibold }}>
              {to.logOut}
            </AppText>
          </AppText>
        </PressableScale>
      </Animated.View>

      <Animated.View entering={enterUp(stagger(1))} style={styles.head}>
        {/* Greets the name live as it is typed. */}
        <AppText style={styles.headline} accessibilityRole="header">
          {first ? to.hello(first) : to.helloEmpty}
        </AppText>
        <AppText variant="bodySm" color="muted" style={{ fontSize: 14, lineHeight: 21 }}>
          {to.subtitle}
        </AppText>
      </Animated.View>

      <Animated.View entering={enterUp(stagger(2))}>
        <GlassCard style={styles.card}>
          <Input
            label={to.nameLabel}
            value={name}
            onChangeText={setTyped}
            placeholder={to.namePlaceholder}
            hint={to.nameHint}
            labelRight={`${name.length}/${NAME_MAX}`}
            maxLength={NAME_MAX}
            autoCapitalize="words"
            autoComplete="name"
            textContentType="name"
            returnKeyType="done"
          />
          <View style={{ gap: spacing.sm }}>
            <AppText variant="overline" color="muted">
              {to.dob.title}
            </AppText>
            <BirthdayPicker
              day={dob?.day ?? null}
              month={dob?.month ?? null}
              year={dob?.year ?? null}
              withYear
              copy={to.dob}
              sheetNote={to.dobSheetNote}
              chosenNote={to.dobCaption}
              initial={{ day: 1, month: 1, year: 2000 }}
              firstYear={1930}
              onChange={(day, month, year) => setPicked({ day, month, year: year ?? 2000 })}
            />
          </View>
        </GlassCard>
      </Animated.View>

      {revealed ? (
        <Animated.View entering={enterUp(0)}>
          <GlassCard style={[styles.card, styles.newCard]}>
            <AppText variant="title">{to.languageTitle}</AppText>
            <LanguageChoice />
            <AppText variant="caption" color="faint">
              {to.languageHint}
            </AppText>
          </GlassCard>
        </Animated.View>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  content: { paddingHorizontal: spacing.xl, gap: spacing.lg },
  scene: { opacity: 0.55 },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: spacing.sm },
  brand: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  head: { gap: spacing.sm, marginTop: spacing.lg },
  headline: { fontFamily: fonts.displayHeavy, fontSize: 32, lineHeight: 38, letterSpacing: 0 },
  card: { gap: spacing.lg },
  // The card that just appeared: a soft pink edge (Desigma 01c).
  newCard: { borderColor: 'rgba(255,77,141,0.35)' },
  hint: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6 },
});
