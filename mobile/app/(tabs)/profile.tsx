import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { router } from 'expo-router';
import { LinearGradient } from 'expo-linear-gradient';
import Animated from 'react-native-reanimated';
import { useBilling, useDeleteAccount, useDisplayName, useLibrary, useMe, useSetPushEnabled } from '@/api/hooks';
import {
  AppText,
  Avatar,
  BrandMark,
  GlassCard,
  Icon,
  LanguageSheet,
  type IconName,
  PlayGlyph,
  PressableScale,
  PreviewMedia,
  Screen,
  SectionHeader,
  TAB_BAR_SPACE,
  Toggle,
  showAlert,
} from '@/components';
import { env } from '@/config/env';
import { features } from '@/config/features';
import { brand } from '@/config/brand';
import { useAppLanguage, useT } from '@/i18n';
import { openSystemSettings, pushPermission, registerDevice, requestPushPermission } from '@/notifications/push';
import { useAuthStore } from '@/store/auth';
import { colors, enterUp, FONT_CAP_TIGHT, gradients, radius, screenPadding, stagger } from '@/theme';
import { initials } from '@/utils/format';
import { libraryShortTitle } from '@/utils/libraryText';
import { openSupport } from '@/utils/support';

const Row = ({
  icon,
  label,
  value,
  tone = 'default',
  right,
  onPress,
}: {
  icon: IconName;
  label: string;
  value?: string;
  tone?: 'default' | 'pink' | 'danger';
  right?: React.ReactNode;
  onPress?: () => void;
}) => {
  const c = tone === 'pink' ? colors.pinkSoft : tone === 'danger' ? colors.danger : colors.text;
  return (
    <PressableScale onPress={onPress} scaleTo={0.99} style={styles.row} accessibilityRole="button" accessibilityLabel={label}>
      <View style={[styles.rowIcon, tone !== 'default' && { backgroundColor: tone === 'danger' ? 'rgba(255,92,92,0.14)' : 'rgba(255,122,168,0.14)' }]}>
        <Icon name={icon} size={18} color={c} />
      </View>
      <AppText variant="body" style={{ flex: 1, color: c }}>
        {label}
      </AppText>
      {right ?? (
        <>
          {value ? (
            <AppText variant="label" color="muted" numberOfLines={1} style={{ flexShrink: 1, maxWidth: '45%' }}>
              {value}
            </AppText>
          ) : null}
          <Icon name="chevronRight" size={18} color={colors.disabled} />
        </>
      )}
    </PressableScale>
  );
};

export default function Profile() {
  const t = useT();
  const tp = t.profile;
  const lang = useAppLanguage();
  const [languageOpen, setLanguageOpen] = useState(false);
  const user = useAuthStore((s) => s.user);
  const signOut = useAuthStore((s) => s.signOut);
  const { data = [] } = useLibrary();
  const deleteAccountMutation = useDeleteAccount();
  const me = useMe();
  const displayName = useDisplayName();
  const setPushEnabled = useSetPushEnabled();
  const [notifications, setNotifications] = useState(true);
  useEffect(() => {
    if (me.data?.pushEnabled !== undefined) setNotifications(me.data.pushEnabled);
  }, [me.data?.pushEnabled]);

  /** On: the phone must allow notifications too (asks, or points to the system settings). Off: the server stops pushing. */
  const toggleNotifications = async (on: boolean) => {
    setNotifications(on);
    if (on) {
      const status = await pushPermission();
      const allowed = status === 'granted' || (status === 'undetermined' && (await requestPushPermission()));
      if (allowed) void registerDevice();
      else if (status !== 'unavailable') {
        showAlert(tp.pushOffTitle, tp.pushOffBody(brand.name), [
          { text: tp.notNow, style: 'cancel' },
          { text: tp.openSettings, onPress: openSystemSettings },
        ]);
      }
    }
    setPushEnabled.mutate(on, {
      onError: () => {
        setNotifications(!on);
        showAlert(tp.pushErrorTitle, tp.pushErrorBody, undefined, { tone: 'error' });
      },
    });
  };

  const billing = useBilling().data;
  const planValue = !billing ? undefined : billing.unlimited ? t.billing.unlimited : billing.freeVideo ? t.billing.freeVideo : t.billing.credits(billing.credits);

  const videos = data.filter((d) => d.kind === 'video');
  const stats = [
    { value: videos.length, label: tp.giftsMade },
    { value: videos.filter((v) => v.status === 'hd').length, label: tp.shared },
    { value: data.filter((d) => d.kind === 'draft').length, label: tp.drafts },
  ];

  const logout = () => {
    void signOut();
    router.replace('/(auth)/login');
  };

  const removeAccount = async () => {
    try {
      await deleteAccountMutation.mutateAsync();
      logout();
    } catch (e) {
      showAlert(tp.deleteErrorTitle, e instanceof Error ? e.message : t.common.pleaseTryAgain, undefined, { tone: 'error' });
    }
  };

  const deleteAccount = () =>
    showAlert(tp.deleteConfirmTitle, tp.deleteConfirmBody, [
      { text: t.common.cancel, style: 'cancel' },
      { text: t.common.delete, style: 'destructive', onPress: () => void removeAccount() },
    ]);

  return (
    <Screen glow="violet" bottomInset={TAB_BAR_SPACE} contentStyle={{ gap: 18 }}>
      <Animated.View entering={enterUp(stagger(0))} style={styles.header}>
        <AppText variant="h1" style={{ flex: 1 }}>
          {tp.title}
        </AppText>
      </Animated.View>

      <Animated.View entering={enterUp(stagger(1))} style={styles.identity}>
        <Avatar text={initials(displayName || tp.guest)} size={96} ring />
        <AppText variant="h3" align="center" numberOfLines={2} style={{ marginTop: 10 }}>
          {displayName || tp.guest}
        </AppText>
        <AppText variant="bodySm" color="muted" numberOfLines={1}>
          {user?.email ?? user?.phone ?? ''}
        </AppText>
        <PressableScale style={styles.edit} accessibilityRole="button">
          <AppText variant="label" maxScale={FONT_CAP_TIGHT}>
            {tp.editProfile}
          </AppText>
        </PressableScale>
      </Animated.View>

      <Animated.View entering={enterUp(stagger(2))} style={{ paddingHorizontal: screenPadding }}>
        <GlassCard tone="soft" padding={16} style={styles.stats}>
          {stats.map((s, i) => (
            <View key={s.label} style={styles.statWrap}>
              <View style={styles.stat}>
                <AppText variant="h2" maxScale={FONT_CAP_TIGHT}>
                  {s.value}
                </AppText>
                <AppText variant="caption" color="muted" align="center" maxScale={FONT_CAP_TIGHT}>
                  {s.label}
                </AppText>
              </View>
              {i < stats.length - 1 ? <View style={styles.divider} /> : null}
            </View>
          ))}
        </GlassCard>
      </Animated.View>

      <Animated.View entering={enterUp(stagger(3))} style={{ gap: 12 }}>
        <SectionHeader title={tp.recentCreations} action={t.common.seeAll} onAction={() => router.push('/(tabs)/library')} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ paddingHorizontal: screenPadding, gap: 10 }}>
          {videos.slice(0, 5).map((v) => {
            const making = v.status === 'making' || v.status === 'failed';
            return (
              <PressableScale
                key={v.id}
                onPress={() =>
                  v.giftId && router.push({ pathname: making ? '/create/making' : '/create/preview', params: { giftId: v.giftId } })
                }
                style={styles.recent}
                accessibilityRole="button"
                accessibilityLabel={tp.openVideo(libraryShortTitle(v))}
              >
                {/* The real poster frame (same as the Library), full 9:16 so nothing is cut off */}
                <PreviewMedia colors={v.colors} posterUri={v.thumbUrl} />
                <LinearGradient colors={gradients.thumbShade} start={{ x: 0, y: 0.45 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} pointerEvents="none" />
                <View style={styles.recentCenter} pointerEvents="none">
                  <View style={styles.recentPlay}>
                    {making ? <Icon name="clock" size={14} /> : <PlayGlyph size={13} />}
                  </View>
                </View>
                <AppText variant="micro" numberOfLines={1} maxScale={1.1} style={{ letterSpacing: 0 }}>
                  {making ? (v.status === 'failed' ? tp.failed : tp.making) : libraryShortTitle(v)}
                </AppText>
              </PressableScale>
            );
          })}
        </ScrollView>
      </Animated.View>

      <Animated.View entering={enterUp(stagger(4))} style={styles.lists}>
        <GlassCard tone="soft" padding={6}>
          {features.freeForAll ? null : <Row icon="card" label={tp.paymentHistory} />}
          {env.credits ? <Row icon="bolt" label={t.billing.title} value={planValue} onPress={() => router.push('/credits')} /> : null}
          <Row icon="star" label={tp.inboxRewards} onPress={() => router.push('/notifications')} />
          <Row icon="bell" label={tp.notifications} right={<Toggle value={notifications} onChange={(v) => void toggleNotifications(v)} label={tp.notifications} />} />
          <Row icon="globe" label={t.common.language} value={t.common.languageNames[lang]} onPress={() => setLanguageOpen(true)} />
        </GlassCard>
        <GlassCard tone="soft" padding={6}>
          <Row icon="help" label={tp.helpSupport} onPress={() => void openSupport(user)} />
          <Row icon="file" label={tp.terms} onPress={() => router.push('/terms')} />
          <Row icon="shield" label={tp.privacy} onPress={() => router.push('/privacy')} />
          <Row icon="refresh" label={tp.refunds} onPress={() => router.push('/refunds')} />
        </GlassCard>
        <GlassCard tone="soft" padding={6}>
          <Row icon="logout" label={tp.logOut} tone="pink" right={<View />} onPress={logout} />
          <Row icon="trash" label={tp.deleteAccount} tone="danger" right={<View />} onPress={deleteAccount} />
        </GlassCard>
        <View style={styles.footer}>
          <View style={{ opacity: 0.5 }}>
            <BrandMark size={18} variant="white" />
          </View>
          <AppText variant="caption" style={{ color: '#5E5873' }}>
            {`${brand.name} v${brand.version}`}
          </AppText>
        </View>
      </Animated.View>
      <LanguageSheet visible={languageOpen} onClose={() => setLanguageOpen(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: screenPadding },
  footer: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6 },
  identity: { alignItems: 'center', gap: 4, paddingHorizontal: screenPadding },
  edit: {
    marginTop: 10,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: radius.md,
    backgroundColor: colors.glass,
    borderWidth: 1,
    borderColor: colors.border,
  },
  stats: { flexDirection: 'row' },
  statWrap: { flex: 1, flexDirection: 'row', alignItems: 'stretch' },
  stat: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 2, paddingHorizontal: 4 },
  divider: { width: 1, alignSelf: 'stretch', marginVertical: 4, backgroundColor: 'rgba(255,255,255,0.1)' },
  // Videos are 9:16: this size shows the whole frame instead of cropping the top and bottom.
  recent: { width: 104, height: Math.round((104 * 16) / 9), borderRadius: radius.lg, overflow: 'hidden', justifyContent: 'flex-end', padding: 10, backgroundColor: colors.glass },
  recentCenter: { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0, alignItems: 'center', justifyContent: 'center' },
  recentPlay: {
    width: 34,
    height: 34,
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
    paddingLeft: 2,
    backgroundColor: 'rgba(10,10,15,0.45)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.25)',
  },
  lists: { paddingHorizontal: screenPadding, gap: 12 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 10, minHeight: 56 },
  rowIcon: { width: 36, height: 36, borderRadius: 11, backgroundColor: colors.glass, alignItems: 'center', justifyContent: 'center' },
});
