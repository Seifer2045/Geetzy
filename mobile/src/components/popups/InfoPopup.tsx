import { StyleSheet, View } from 'react-native';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import type { Popup } from '@/api/types';
import { useT } from '@/i18n';
import { colors, fonts, gradients, spacing } from '@/theme';
import { shortDate } from '@/utils/format';
import { AppText } from '../AppText';
import { Button } from '../Button';

/**
 * A notice from the admin (Desigma N8): the admin's picture on top (or the brand gradient), title, text, an optional button
 * that opens a screen in the app. Shown once, until closed.
 */
export const InfoPopup = ({ popup, onCta }: { popup: Popup; onCta: () => void }) => {
  const t = useT();
  return (
    <View>
      <View style={styles.header}>
        {popup.imageUrl ? (
          <Image source={{ uri: popup.imageUrl }} style={StyleSheet.absoluteFill} contentFit="cover" transition={200} accessibilityIgnoresInvertColors />
        ) : (
          <LinearGradient colors={gradients.collection} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} />
        )}
        <LinearGradient colors={['rgba(26,23,36,0)', colors.surfaceRaised]} style={styles.fade} />
      </View>
      <View style={styles.body}>
        <AppText variant="h3" style={styles.title} accessibilityRole="header">
          {popup.title}
        </AppText>
        {popup.body ? (
          <AppText variant="bodySm" color="muted" style={styles.text}>
            {popup.body}
          </AppText>
        ) : null}
        {popup.ctaLabel && popup.ctaRoute ? <Button label={popup.ctaLabel} onPress={onCta} style={styles.cta} /> : null}
        {popup.endsAt ? (
          <AppText variant="caption" color="faint" align="center" style={styles.ends}>
            {t.popups.until(shortDate(popup.endsAt))}
          </AppText>
        ) : null}
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  header: { height: 190, overflow: 'hidden' },
  fade: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 70 },
  body: { paddingHorizontal: spacing.xl, paddingTop: spacing.xs, paddingBottom: spacing.xl },
  title: { fontFamily: fonts.extrabold },
  text: { marginTop: spacing.xs },
  cta: { marginTop: spacing.xxl },
  ends: { marginTop: spacing.sm },
});
