import { Linking, StyleSheet, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Defs, Ellipse, RadialGradient, Stop } from 'react-native-svg';
import type { Popup } from '@/api/types';
import { brand } from '@/config/brand';
import { useT } from '@/i18n';
import { colors, fonts, gradients, radius, spacing } from '@/theme';
import { AppText } from '../AppText';
import { Button } from '../Button';
import { Icon } from '../Icon';
import { POPUP_WIDTH } from './PopupShell';

const ANDROID_PACKAGE = 'com.geetzy.app';

/** Play Store app page (the store app first, the website if that fails). */
export const openStore = async (storeUrl: string | null) => {
  const web = storeUrl || `https://play.google.com/store/apps/details?id=${ANDROID_PACKAGE}`;
  try {
    await Linking.openURL(`market://details?id=${ANDROID_PACKAGE}`);
  } catch {
    await Linking.openURL(web).catch(() => undefined);
  }
};

/**
 * "Update the app" (Desigma N7). Soft = closable, shown once. Force = no close button, Back does nothing, shown on every
 * start until the app is on the admin's minimum version.
 */
export const UpdatePopup = ({ popup }: { popup: Popup }) => {
  const t = useT().popups;
  return (
    <View>
      <View style={styles.header}>
        <LinearGradient colors={[gradients.collection[0], '#2E1A6B']} style={StyleSheet.absoluteFill} />
        <Svg width="100%" height="100%" style={StyleSheet.absoluteFill}>
          <Defs>
            <RadialGradient id="updA" cx="50%" cy="50%" rx="50%" ry="50%">
              <Stop offset="0" stopColor={colors.violet} stopOpacity={0.85} />
              <Stop offset="1" stopColor={colors.violet} stopOpacity={0} />
            </RadialGradient>
            <RadialGradient id="updB" cx="50%" cy="50%" rx="50%" ry="50%">
              <Stop offset="0" stopColor={colors.pink} stopOpacity={0.7} />
              <Stop offset="1" stopColor={colors.pink} stopOpacity={0} />
            </RadialGradient>
          </Defs>
          <Ellipse cx="74%" cy="38%" rx="34%" ry="52%" fill="url(#updA)" />
          <Ellipse cx="28%" cy="72%" rx="32%" ry="46%" fill="url(#updB)" />
        </Svg>
        <View style={styles.ring}>
          <Icon name="upload" size={36} strokeWidth={1.8} />
        </View>
      </View>
      <View style={styles.body}>
        {popup.minVersion ? (
          <View style={styles.pill}>
            <AppText variant="micro" style={styles.pillText}>
              {t.version(popup.minVersion)}
            </AppText>
          </View>
        ) : null}
        <AppText variant="h3" align="center" style={styles.title} accessibilityRole="header">
          {popup.force && !popup.title ? t.updateToContinue : popup.title}
        </AppText>
        {popup.body ? (
          <AppText variant="bodySm" color="muted" align="center" style={styles.text}>
            {popup.body}
          </AppText>
        ) : null}
        <Button label={popup.ctaLabel || t.updateNow} onPress={() => void openStore(popup.storeUrl)} style={styles.cta} />
        <AppText variant="caption" color="faint" align="center" style={styles.hint}>
          {popup.force ? t.unsupported(brand.name) : t.storeHint}
        </AppText>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  header: { height: 150, alignItems: 'center', justifyContent: 'center', overflow: 'hidden', width: '100%' },
  ring: {
    width: 90,
    height: 90,
    borderRadius: 45,
    backgroundColor: 'rgba(255,255,255,0.08)',
    borderWidth: 1.5,
    borderColor: 'rgba(255,255,255,0.3)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  body: { paddingHorizontal: spacing.xxl, paddingTop: spacing.md, paddingBottom: spacing.xl, alignItems: 'center', maxWidth: POPUP_WIDTH + 40 },
  pill: { backgroundColor: 'rgba(124,92,255,0.2)', borderRadius: radius.pill, paddingHorizontal: spacing.md, paddingVertical: 4 },
  pillText: { color: '#B39DFF' },
  title: { marginTop: spacing.md, fontFamily: fonts.extrabold },
  text: { marginTop: spacing.sm },
  cta: { marginTop: spacing.xxl, alignSelf: 'stretch' },
  hint: { marginTop: spacing.sm },
});
