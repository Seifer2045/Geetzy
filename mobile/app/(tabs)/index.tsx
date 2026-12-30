import { ScrollView, StyleSheet, View } from 'react-native';
import { router } from 'expo-router';
import Animated from 'react-native-reanimated';
import { useDisplayName, useHome, useUnreadCount } from '@/api/hooks';
import type { Template } from '@/api/types';
import { useCategoryTiles } from '@/hooks/useCategoryTiles';
import {
  AppText,
  Avatar,
  CreditPill,
  GradientFill,
  Icon,
  IconButton,
  Lottie,
  PressableScale,
  Screen,
  SectionHeader,
  TAB_BAR_SPACE,
  TemplateGrid,
  useTemplateGrid,
  Vinyl,
  LoadingView,
} from '@/components';
import { peekScrollProps } from '@/hooks/usePeek';
import { useT } from '@/i18n';
import { colors, enterUp, FONT_CAP_TIGHT, fonts, gradients, MAX_WIDE_W, radius, screenPadding, shadows, stagger, useLayout } from '@/theme';
import { greeting, initials } from '@/utils/format';


const openTemplates = (occasion?: string) => {
  // The flow's occasion is set from the picked template (templates.tsx), so only the category filter is passed on.
  router.push(occasion ? { pathname: '/create/templates', params: { occasion } } : '/create/templates');
};

const openTemplate = (t: Template) => router.push({ pathname: '/create/template/[id]', params: { id: t.id } });

export default function Home() {
  const t = useT();
  const tiles = useCategoryTiles();
  const { data: picks = [], isLoading } = useHome();
  const { cardW, cardH } = useTemplateGrid(MAX_WIDE_W);
  const { isNarrow } = useLayout();
  const name = useDisplayName(); // the name confirmed in onboarding
  const firstName = name.split(' ')[0] || t.home.there;
  const unread = useUnreadCount();

  return (
    <Screen glow="top" bottomInset={TAB_BAR_SPACE} maxWidth={MAX_WIDE_W} contentStyle={{ gap: 22 }} scrollProps={peekScrollProps}>
      {/* Header */}
      <Animated.View entering={enterUp(stagger(0))} style={styles.header}>
        <Avatar text={initials(name || 'R')[0] ?? 'R'} />
        <View style={{ flex: 1 }}>
          <AppText variant="caption" color="muted">
            {greeting()}
          </AppText>
          <AppText variant="title" numberOfLines={1} style={{ fontSize: 18 }}>
            {firstName}
          </AppText>
        </View>
        <CreditPill />
        <IconButton
          icon="bell"
          label={unread ? t.home.notificationsUnread(unread) : t.home.notifications}
          onPress={() => router.push('/notifications')}
        >
          <Icon name="bell" size={20} />
          {unread > 0 ? (
            unread > 1 ? (
              <View style={styles.count}>
                <AppText variant="micro" maxScale={1} style={styles.countText}>
                  {unread > 9 ? '9+' : unread}
                </AppText>
              </View>
            ) : (
              <View style={styles.dot} />
            )
          ) : null}
        </IconButton>
      </Animated.View>

      {/* Hero */}
      <Animated.View entering={enterUp(stagger(1))} style={{ paddingHorizontal: screenPadding }}>
        <PressableScale onPress={() => openTemplates('birthday')} style={[styles.heroShadow]} accessibilityRole="button" accessibilityLabel={t.home.heroLabel}>
          <GradientFill colors={gradients.hero} style={styles.hero}>
            <View style={styles.heroShine} />
            <View style={{ flex: 1, gap: 10 }}>
              <View style={styles.pill}>
                <AppText variant="micro" maxScale={1.1}>
                  {t.home.heroPill}
                </AppText>
              </View>
              <AppText variant="h3" maxScale={1.15} style={{ fontFamily: fonts.bold, fontSize: 21, lineHeight: 25 }}>
                {t.home.heroTitle}
              </AppText>
              <View style={styles.cta}>
                <AppText variant="label" maxScale={FONT_CAP_TIGHT} style={{ color: colors.ink, flexShrink: 1 }}>
                  {t.home.createNow}
                </AppText>
                <Icon name="arrowRight" size={16} color={colors.ink} strokeWidth={2.2} />
              </View>
            </View>
            <View style={[styles.vinylWrap, isNarrow && styles.vinylWrapNarrow]}>
              <Vinyl size={isNarrow ? 80 : 104} />
              <Lottie name="notes" style={styles.heroNotes} />
            </View>
          </GradientFill>
        </PressableScale>
      </Animated.View>

      {/* Occasions */}
      <Animated.View entering={enterUp(stagger(2))} style={{ gap: 12 }}>
        <SectionHeader title={t.home.occasions} action={t.common.seeAll} onAction={() => openTemplates()} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.hRow}>
          {tiles.map((o) => (
            <PressableScale
              key={o.id}
              disabled={o.soon}
              onPress={() => openTemplates(o.id)}
              accessibilityRole="button"
              accessibilityLabel={o.soon ? t.home.comingSoon(o.label) : o.label}
              style={styles.occ}
            >
              <GradientFill colors={o.colors} vertical style={[styles.occIcon, o.soon && { opacity: 0.55 }]}>
                <Icon name={o.icon} size={22} />
              </GradientFill>
              <AppText variant="caption" align="center" numberOfLines={2} maxScale={FONT_CAP_TIGHT} style={{ color: o.soon ? colors.faint : colors.text, fontSize: 11 }}>
                {o.label}
              </AppText>
              {o.soon ? (
                <View style={styles.soon}>
                  <AppText variant="micro" maxScale={1} style={{ color: colors.goldInk, fontSize: 8 }}>
                    {t.home.soon}
                  </AppText>
                </View>
              ) : null}
            </PressableScale>
          ))}
        </ScrollView>
      </Animated.View>

      {/* Top templates: the admin's Home list, in its order, as a grid (admin → Home screen) */}
      {isLoading || picks.length > 0 ? (
        <Animated.View entering={enterUp(stagger(3))} style={{ gap: 12 }}>
          <SectionHeader title={t.home.topTemplates} action={t.common.seeAll} onAction={() => router.push('/(tabs)/explore')} />
          {isLoading ? (
            <LoadingView minHeight={cardH} label={t.components.templateGrid.loading} />
          ) : (
            <TemplateGrid
              templates={picks}
              cardW={cardW}
              cardH={cardH}
              onPress={openTemplate}
            />
          )}
        </Animated.View>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: screenPadding },
  dot: { position: 'absolute', top: 9, right: 9, width: 8, height: 8, borderRadius: 4, backgroundColor: colors.pink },
  count: {
    position: 'absolute',
    top: 4,
    right: 3,
    minWidth: 17,
    minHeight: 17,
    paddingHorizontal: 4,
    borderRadius: 9,
    backgroundColor: colors.pink,
    borderWidth: 1.5,
    borderColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  countText: { fontSize: 9, lineHeight: 11, letterSpacing: 0 },
  heroShadow: { borderRadius: radius.xxl, ...shadows.brandGlow, shadowColor: '#B44CF0' },
  hero: { borderRadius: radius.xxl, padding: 20, paddingRight: 12, flexDirection: 'row', alignItems: 'center', overflow: 'hidden' },
  heroShine: { position: 'absolute', width: 200, height: 200, borderRadius: 100, top: -90, right: -40, backgroundColor: 'rgba(255,255,255,0.14)' },
  pill: { alignSelf: 'flex-start', backgroundColor: 'rgba(255,255,255,0.2)', borderRadius: 8, paddingHorizontal: 8, paddingVertical: 4 },
  cta: { alignSelf: 'flex-start', flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: colors.text, borderRadius: 12, paddingLeft: 14, paddingRight: 12, paddingVertical: 9 },
  vinylWrap: { width: 110, height: 110, alignItems: 'center', justifyContent: 'center' },
  vinylWrapNarrow: { width: 86, height: 86 },
  heroNotes: { position: 'absolute', width: 130, height: 130, top: -26, right: -18 },
  hRow: { paddingHorizontal: screenPadding, gap: 12 },
  occ: {
    width: 76,
    minHeight: 98,
    paddingVertical: 10,
    paddingHorizontal: 4,
    borderRadius: radius.lg + 2,
    backgroundColor: colors.glassSoft,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
  },
  occIcon: { width: 42, height: 42, borderRadius: 14, alignItems: 'center', justifyContent: 'center' },
  soon: { position: 'absolute', top: 6, right: 6, backgroundColor: colors.gold, borderRadius: 6, paddingHorizontal: 5, paddingVertical: 2 },
});
