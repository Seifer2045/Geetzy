import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Defs, RadialGradient, Stop } from 'react-native-svg';
import { useT } from '@/i18n';
import { pushPermission, registerDevice, requestPushPermission } from '@/notifications/push';
import { colors, gradients, radius, shadows, spacing } from '@/theme';
import { AppText } from './AppText';
import { BottomSheet } from './BottomSheet';
import { Button } from './Button';
import { Icon } from './Icon';
import { PressableScale } from './PressableScale';
import { usePopupsIdle } from './popups/PopupHost';

const KEY = 'push.prompt';
const ASK_AGAIN_MS = 3 * 86_400_000;

type Saved = { state: 'later' | 'done'; at: number };

const read = async (): Promise<Saved | null> => {
  try {
    const raw = await AsyncStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as Saved) : null;
  } catch {
    return null;
  }
};
const save = (state: Saved['state']) => AsyncStorage.setItem(KEY, JSON.stringify({ state, at: Date.now() })).catch(() => undefined);

/**
 * Asks for notifications in our own words before Android's system dialog (Desigma N9), so a "no" is not final:
 * "Not now" asks again once, 3 days later. Already allowed = the phone is just registered, no sheet.
 * Waits until no admin pop-up is on screen. Mounted in the tabs layout.
 */
export const PushPrompt = () => {
  const t = useT().popups;
  const idle = usePopupsIdle();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    void (async () => {
      const status = await pushPermission();
      if (status === 'granted') {
        void registerDevice();
        return;
      }
      if (status !== 'undetermined' || !idle) return;
      const saved = await read();
      if (saved?.state === 'done' || (saved?.state === 'later' && Date.now() - saved.at < ASK_AGAIN_MS)) return;
      if (alive) setTimeout(() => alive && setOpen(true), 900);
    })();
    return () => {
      alive = false;
    };
  }, [idle]);

  const allow = async () => {
    setBusy(true);
    const ok = await requestPushPermission();
    if (ok) void registerDevice();
    await save('done');
    setBusy(false);
    setOpen(false);
  };

  const later = async () => {
    const saved = await read();
    await save(saved?.state === 'later' ? 'done' : 'later'); // the second "not now" is final
    setOpen(false);
  };

  return (
    <BottomSheet visible={open} onClose={() => void later()} maxHeightRatio={0.7}>
      <View style={styles.body}>
        <View style={styles.iconWrap}>
          <Svg width={120} height={120} style={StyleSheet.absoluteFill} pointerEvents="none">
            <Defs>
              <RadialGradient id="bellGlow" cx="50%" cy="50%" rx="50%" ry="50%">
                <Stop offset="0" stopColor={colors.pink} stopOpacity={0.45} />
                <Stop offset="1" stopColor={colors.pink} stopOpacity={0} />
              </RadialGradient>
            </Defs>
            <Circle cx={60} cy={60} r={60} fill="url(#bellGlow)" />
          </Svg>
          <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[styles.tile, shadows.brandGlow]}>
            <Icon name="bell" size={28} strokeWidth={2} />
          </LinearGradient>
        </View>
        <AppText variant="h3" align="center" accessibilityRole="header">
          {t.pushTitle}
        </AppText>
        <AppText variant="bodySm" color="muted" align="center" style={styles.text}>
          {t.pushBody}
        </AppText>
        <Button label={t.pushAllow} onPress={() => void allow()} loading={busy} style={styles.allow} />
        <PressableScale onPress={() => void later()} accessibilityRole="button" style={styles.later}>
          <AppText variant="label" color="textSecondary">
            {t.notNow}
          </AppText>
        </PressableScale>
      </View>
    </BottomSheet>
  );
};

const styles = StyleSheet.create({
  body: { alignItems: 'center', paddingHorizontal: spacing.xl, paddingTop: spacing.sm },
  iconWrap: { width: 120, height: 120, alignItems: 'center', justifyContent: 'center', marginTop: -spacing.md },
  tile: { width: 64, height: 64, borderRadius: radius.xl, alignItems: 'center', justifyContent: 'center' },
  text: { marginTop: spacing.xs, maxWidth: 300 },
  allow: { alignSelf: 'stretch', marginTop: spacing.xxl },
  later: { paddingVertical: spacing.md, paddingHorizontal: spacing.xl, marginTop: spacing.xs },
});
