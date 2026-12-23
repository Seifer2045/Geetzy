import { StyleSheet, View } from 'react-native';
import { useAppLanguage, useT, type AppLanguage } from '@/i18n';
import { useSettings } from '@/store/settings';
import { colors, FONT_CAP_TIGHT, fonts, gradients, radius, spacing } from '@/theme';
import { fontFor } from '@/i18n/font';
import { AppText } from './AppText';
import { BottomSheet } from './BottomSheet';
import { Icon } from './Icon';
import { PressableScale } from './PressableScale';
import { GradientFill } from './primitives';

const LANGS: AppLanguage[] = ['en', 'hi'];

/** Profile → Language: a sheet with English / हिन्दी (each name in its own script). The whole app switches at once. */
export const LanguageSheet = ({ visible, onClose }: { visible: boolean; onClose: () => void }) => {
  const t = useT();
  const lang = useAppLanguage();
  const setLang = useSettings((s) => s.setAppLanguage);
  return (
    <BottomSheet visible={visible} onClose={onClose} title={t.common.languageTitle}>
      <AppText variant="bodySm" color="muted" style={styles.hint}>
        {t.common.languageHint}
      </AppText>
      {LANGS.map((l) => {
        const on = l === lang;
        return (
          <PressableScale
            key={l}
            haptic="selection"
            onPress={() => {
              setLang(l);
              onClose();
            }}
            style={[styles.row, on && styles.rowOn]}
            accessibilityRole="button"
            accessibilityState={{ selected: on }}
          >
            <AppText variant="body" color={on ? 'text' : 'textSecondary'} style={[{ flex: 1 }, on ? styles.rowOnText : undefined]}>
              {t.common.languageNames[l]}
            </AppText>
            {on ? <Icon name="check" size={18} color={colors.pink} strokeWidth={2.4} /> : null}
          </PressableScale>
        );
      })}
    </BottomSheet>
  );
};

/** Small "EN | हि" switch for the login screen (before sign-in). */
export const LanguagePill = () => {
  const t = useT();
  const lang = useAppLanguage();
  const setLang = useSettings((s) => s.setAppLanguage);
  return (
    <View style={styles.pill} accessibilityRole="radiogroup" accessibilityLabel={t.common.languageTitle}>
      {LANGS.map((l) => {
        const on = l === lang;
        return (
          <PressableScale
            key={l}
            haptic="selection"
            onPress={() => setLang(l)}
            style={[styles.pillItem, on && styles.pillItemOn]}
            accessibilityRole="radio"
            accessibilityState={{ selected: on }}
            accessibilityLabel={t.common.languageNames[l]}
          >
            <AppText variant="label" maxScale={1.1} style={{ color: on ? colors.text : colors.muted }}>
              {l === 'en' ? 'EN' : 'हि'}
            </AppText>
          </PressableScale>
        );
      })}
    </View>
  );
};

/** The sign of each script, drawn big on its tile. */
const GLYPH: Record<AppLanguage, string> = { en: 'Aa', hi: 'अ' };

/**
 * Onboarding: two big tiles, English | हिन्दी. Each name is written in its own script and font. Picking one switches
 * the whole app at once (the screen re-renders in that language).
 */
export const LanguageChoice = () => {
  const t = useT();
  const lang = useAppLanguage();
  const setLang = useSettings((s) => s.setAppLanguage);
  return (
    <View style={styles.choices} accessibilityRole="radiogroup" accessibilityLabel={t.common.languageTitle}>
      {LANGS.map((l) => {
        const on = l === lang;
        const tile = (
          <View style={[styles.tile, on && styles.tileOn]}>
            <AppText maxScale={FONT_CAP_TIGHT} style={[styles.glyph, { fontFamily: fonts.displayHeavy, color: on ? colors.text : colors.textSecondary }]}>
              {GLYPH[l]}
            </AppText>
            <AppText variant="label" maxScale={FONT_CAP_TIGHT} numberOfLines={1} style={{ color: on ? colors.text : colors.muted, fontFamily: fontFor(fonts.semibold, l) }}>
              {t.common.languageNames[l]}
            </AppText>
            {on ? (
              <GradientFill style={styles.tick}>
                <Icon name="check" size={12} strokeWidth={3} />
              </GradientFill>
            ) : null}
          </View>
        );
        return (
          <PressableScale
            key={l}
            haptic="selection"
            onPress={() => setLang(l)}
            style={{ flex: 1 }}
            accessibilityRole="radio"
            accessibilityState={{ selected: on }}
            accessibilityLabel={t.common.languageNames[l]}
          >
            {on ? (
              // Gradient ring: a 1.5 px brand gradient around the tile.
              <GradientFill colors={gradients.brand} style={styles.ring}>
                {tile}
              </GradientFill>
            ) : (
              <View style={styles.ringOff}>{tile}</View>
            )}
          </PressableScale>
        );
      })}
    </View>
  );
};

const styles = StyleSheet.create({
  choices: { flexDirection: 'row', gap: spacing.md },
  ring: { borderRadius: radius.lg, padding: 1.5 },
  ringOff: { borderRadius: radius.lg, padding: 1.5, backgroundColor: colors.border },
  tile: {
    minHeight: 96,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.sm,
    borderRadius: radius.lg - 1.5,
    backgroundColor: colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  tileOn: { backgroundColor: colors.surfaceRaised },
  glyph: { fontSize: 30, lineHeight: 42, letterSpacing: 0 },
  tick: { position: 'absolute', top: 8, right: 8, width: 20, height: 20, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  hint: { paddingHorizontal: spacing.md, marginBottom: spacing.sm },
  row: {
    minHeight: 52,
    paddingVertical: spacing.sm,
    gap: spacing.sm,
    borderRadius: radius.md,
    paddingHorizontal: spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  rowOn: { backgroundColor: 'rgba(255,77,141,0.12)' },
  rowOnText: { fontFamily: fonts.semibold },
  pill: {
    flexDirection: 'row',
    padding: 3,
    borderRadius: radius.pill,
    backgroundColor: colors.glass,
    borderWidth: 1,
    borderColor: colors.border,
  },
  pillItem: { minWidth: 40, minHeight: 30, paddingVertical: 4, paddingHorizontal: 10, borderRadius: radius.pill, alignItems: 'center', justifyContent: 'center' },
  pillItemOn: { backgroundColor: colors.glassStrong },
});
