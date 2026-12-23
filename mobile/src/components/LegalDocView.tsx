import { useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated from 'react-native-reanimated';
import type { KeyboardAwareScrollViewRef } from 'react-native-keyboard-controller';
import type { LegalBlock, LegalBullet, LegalDoc, LegalHighlight } from '@/content/legal';
import { useAppLanguage, useT, type AppLanguage } from '@/i18n';
import { useAuthStore } from '@/store/auth';
import { colors, enterUp, radius, screenPadding, spacing, stagger } from '@/theme';
import { openSupport } from '@/utils/support';
import { AppText } from './AppText';
import { Button } from './Button';
import { Icon } from './Icon';
import { GlassCard, GradientFill } from './primitives';
import { PressableScale } from './PressableScale';
import { Screen } from './Screen';
import { TopBar } from './TopBar';

const num = (i: number) => String(i + 1).padStart(2, '0');

const Bullet = ({ item }: { item: LegalBullet }) => (
  <View style={styles.bullet}>
    <GradientFill style={styles.dot} />
    <AppText variant="bodySm" color="textSecondary" style={styles.para}>
      {typeof item === 'string' ? (
        item
      ) : (
        <>
          <AppText variant="label" style={styles.term}>{`${item.term}: `}</AppText>
          {item.text}
        </>
      )}
    </AppText>
  </View>
);

const Block = ({ block }: { block: LegalBlock }) =>
  typeof block === 'string' ? (
    <AppText variant="bodySm" color="textSecondary" style={styles.para}>
      {block}
    </AppText>
  ) : (
    <View style={{ gap: spacing.sm }}>
      {block.bullets.map((b, i) => (
        <Bullet key={i} item={b} />
      ))}
    </View>
  );

/** "At a glance" cards (refund policy): gradient icon tile + title + one line. */
const Highlights = ({ items, title }: { items: LegalHighlight[]; title: string }) => (
  <View style={styles.glance}>
    <AppText variant="overline" color="muted">
      {title}
    </AppText>
    {items.map((h) => (
      <GlassCard key={h.title} tone="soft" padding={spacing.md} style={styles.glanceCard}>
        <GradientFill style={styles.glanceIcon}>
          <Icon name={h.icon} size={18} color={colors.text} />
        </GradientFill>
        <View style={{ flex: 1, gap: 2 }}>
          <AppText variant="label">{h.title}</AppText>
          <AppText variant="caption" color="textSecondary" style={styles.para}>
            {h.text}
          </AppText>
        </View>
      </GlassCard>
    ))}
  </View>
);

/**
 * A Terms / Privacy / Refunds style document: header, collapsible contents, numbered sections, contact card.
 * `hindi` = its Hindi translation: shown first when the app is in Hindi, with a switch to the English original
 * (which prevails) and back.
 */
export const LegalDocView = ({ doc: english, hindi, shortTitle }: { doc: LegalDoc; hindi?: LegalDoc; shortTitle?: string }) => {
  const t = useT();
  const appLang = useAppLanguage();
  const [docLang, setDocLang] = useState<AppLanguage>(appLang);
  const doc = docLang === 'hi' && hindi ? hindi : english;
  const other: AppLanguage = docLang === 'hi' ? 'en' : 'hi';
  const user = useAuthStore((s) => s.user);
  const scrollRef = useRef<KeyboardAwareScrollViewRef>(null);
  const offsets = useRef<Record<string, number>>({});
  const [showContents, setShowContents] = useState(false);

  const jumpTo = (id: string) => {
    const y = offsets.current[id];
    if (y !== undefined) scrollRef.current?.scrollTo({ y: Math.max(0, y - spacing.md), animated: true });
  };

  return (
    <Screen glow="violet" scrollRef={scrollRef} contentStyle={styles.content}>
      <TopBar title={shortTitle ?? doc.title} />

      <Animated.View entering={enterUp(stagger(0))} style={styles.hero}>
        <AppText variant="overline" color="pinkSoft">
          {t.legal.ui.overline}
        </AppText>
        <AppText variant="h1">{doc.title}</AppText>
        <View style={styles.updated}>
          <Icon name="clock" size={14} color={colors.muted} />
          <AppText variant="caption" color="muted">{t.legal.ui.lastUpdated(doc.updated)}</AppText>
        </View>
        {hindi ? (
          <PressableScale
            onPress={() => {
              offsets.current = {};
              setDocLang(other);
            }}
            style={styles.langSwitch}
            accessibilityRole="button"
          >
            <Icon name="globe" size={14} color={colors.pinkSoft} />
            <AppText variant="label" color="pinkSoft">
              {t.legal.ui.readIn[other]}
            </AppText>
          </PressableScale>
        ) : null}
        {doc.intro.split('\n\n').map((para, i, all) =>
          // The Hindi documents start with a short "English prevails" note: shown smaller, as a note.
          all.length > 1 && i === 0 ? (
            <View key={i} style={styles.note}>
              <AppText variant="caption" color="muted" style={styles.para}>
                {para}
              </AppText>
            </View>
          ) : (
            <AppText key={i} variant="bodySm" color="textSecondary" style={[styles.para, { marginTop: spacing.sm }]}>
              {para}
            </AppText>
          ),
        )}
      </Animated.View>

      {doc.highlights?.length ? (
        <Animated.View entering={enterUp(stagger(1))} style={styles.pad}>
          <Highlights items={doc.highlights} title={t.legal.ui.atAGlance} />
        </Animated.View>
      ) : null}

      <Animated.View entering={enterUp(stagger(doc.highlights?.length ? 2 : 1))} style={styles.pad}>
        <GlassCard tone="soft" padding={6}>
          <PressableScale
            onPress={() => setShowContents((v) => !v)}
            scaleTo={0.99}
            style={styles.tocHead}
            accessibilityRole="button"
            accessibilityState={{ expanded: showContents }}
            accessibilityLabel={t.legal.ui.onThisPage}
          >
            <View style={styles.tocIcon}>
              <Icon name="file" size={18} color={colors.text} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="body">{t.legal.ui.onThisPage}</AppText>
              <AppText variant="caption" color="muted">{t.legal.ui.sections(doc.sections.length)}</AppText>
            </View>
            <View style={showContents ? { transform: [{ rotate: '180deg' }] } : null}>
              <Icon name="chevronDown" size={18} color={colors.muted} />
            </View>
          </PressableScale>
          {showContents
            ? doc.sections.map((s, i) => (
                <PressableScale key={s.id} onPress={() => jumpTo(s.id)} scaleTo={0.99} style={styles.tocRow} accessibilityRole="link">
                  <AppText variant="caption" color="pinkSoft" style={styles.tocNum}>
                    {num(i)}
                  </AppText>
                  <AppText variant="bodySm" style={{ flex: 1 }}>
                    {s.heading}
                  </AppText>
                  <Icon name="chevronRight" size={16} color={colors.disabled} />
                </PressableScale>
              ))
            : null}
        </GlassCard>
      </Animated.View>

      {doc.sections.map((s, i) => (
        <View
          key={s.id}
          style={[styles.pad, styles.section]}
          onLayout={(e) => {
            offsets.current[s.id] = e.nativeEvent.layout.y;
          }}
        >
          <View style={styles.sectionHead}>
            <AppText variant="label" color="pinkSoft" style={styles.sectionNum}>
              {num(i)}
            </AppText>
            <AppText variant="title" style={{ flex: 1 }} accessibilityRole="header">
              {s.heading}
            </AppText>
          </View>
          <View style={styles.sectionBody}>
            {s.blocks.map((b, j) => (
              <Block key={j} block={b} />
            ))}
          </View>
        </View>
      ))}

      <View style={styles.pad}>
        <GlassCard padding={spacing.xl} style={{ gap: spacing.md }}>
          <View style={styles.contactHead}>
            <View style={styles.tocIcon}>
              <Icon name="help" size={18} color={colors.text} />
            </View>
            <AppText variant="title" style={{ flex: 1 }}>
              {t.legal.ui.questionTitle}
            </AppText>
          </View>
          <AppText variant="bodySm" color="textSecondary" style={styles.para}>
            {t.legal.ui.questionText}
          </AppText>
          <Button label={t.legal.ui.emailUs} variant="glass" onPress={() => void openSupport(user)} />
        </GlassCard>
      </View>
    </Screen>
  );
};

const styles = StyleSheet.create({
  content: { gap: spacing.xl },
  pad: { paddingHorizontal: screenPadding },
  hero: { paddingHorizontal: screenPadding, gap: spacing.xs },
  updated: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  langSwitch: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', paddingVertical: 4 },
  para: { lineHeight: 20 },
  tocHead: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, padding: 10, minHeight: 56 },
  tocIcon: { width: 36, height: 36, borderRadius: 11, backgroundColor: colors.glass, alignItems: 'center', justifyContent: 'center' },
  tocRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingVertical: 10, paddingHorizontal: 10, minHeight: 44 },
  tocNum: { width: 36, textAlign: 'center' },
  section: { gap: spacing.md },
  sectionHead: { flexDirection: 'row', alignItems: 'baseline', gap: spacing.md },
  sectionNum: { minWidth: 22 },
  sectionBody: { gap: spacing.md, paddingLeft: 22 + spacing.md },
  bullet: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.sm + 2 },
  dot: { width: 6, height: 6, borderRadius: radius.pill, marginTop: 7 },
  term: { color: colors.text, fontSize: 13, lineHeight: 20 },
  contactHead: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  note: { marginTop: spacing.sm, borderLeftWidth: 2, borderLeftColor: colors.pinkSoft, paddingLeft: spacing.sm + 2, opacity: 0.9 },
  glance: { gap: spacing.sm },
  glanceCard: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  glanceIcon: { width: 40, height: 40, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
});
