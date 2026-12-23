import { useMemo, useState } from 'react';
import { RefreshControl, ScrollView, SectionList, StyleSheet, View } from 'react-native';
import { router, type Href } from 'expo-router';
import Animated, { FadeOut, LinearTransition, useReducedMotion } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import {
  useArchiveNotifications,
  useDeleteNotifications,
  useMarkRead,
  useNotifications,
  useRestoreNotifications,
  useRewards,
} from '@/api/hooks';
import type { AppNotification, NotificationBox, Rewards } from '@/api/types';
import {
  AppText,
  Button,
  GlowBackground,
  Icon,
  Lottie,
  PressableScale,
  Segmented,
  SwipeRow,
  TopBar,
  UndoToastHost,
  closeOpenSwipeRow,
  showUndo,
  type IconName,
  type SwipeA11y,
  type SwipeAction,
  BrandLoader,
} from '@/components';
import { useT } from '@/i18n';
import { colors, enterUp, FONT_CAP_TIGHT, fonts, gradients, MAX_CONTENT_W, radius, screenPadding, spacing } from '@/theme';
import { daysLeft, timeAgo } from '@/utils/format';

type Section = { key: 'today' | 'earlier'; data: AppNotification[] };

const startOfToday = () => {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d.getTime();
};

const KIND: Record<'video_ready' | 'video_failed' | 'admin', { icon: IconName; color: string }> = {
  video_ready: { icon: 'film', color: colors.success },
  video_failed: { icon: 'alertCircle', color: colors.danger },
  admin: { icon: 'sparkle', color: colors.magenta },
};

/** '#RRGGBB' → rgba with alpha (icon tiles). */
const tint = (hex: string, a: number) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

/**
 * Notifications (Desigma "Notifications v1": N1/N2, swipe + archive N10–N13): Inbox | Archived tabs, rewards strip,
 * Today / Earlier. Swipe a card left: Archive + Delete (inbox) or To inbox + Delete (archived); each shows an Undo toast.
 */
export default function NotificationsScreen() {
  const t = useT();
  const insets = useSafeAreaInsets();
  const reduceMotion = useReducedMotion();
  const [box, setBox] = useState<NotificationBox>('inbox');
  const inbox = useNotifications('inbox');
  const archived = useNotifications('archived'); // loaded too, so the tab switch is instant
  const list = box === 'inbox' ? inbox : archived;
  const rewards = useRewards();
  const markRead = useMarkRead();
  const archive = useArchiveNotifications();
  const remove = useDeleteNotifications();
  const restore = useRestoreNotifications();
  const [refreshing, setRefreshing] = useState(false);

  const items = list.data?.items ?? [];
  const unread = inbox.data?.unreadCount ?? 0;
  const archivedCount = inbox.data?.archivedCount ?? archived.data?.archivedCount ?? archived.data?.items.length ?? 0;
  const sections = useMemo<Section[]>(() => {
    const today = startOfToday();
    const now = items.filter((n) => new Date(n.createdAt).getTime() >= today);
    const before = items.filter((n) => new Date(n.createdAt).getTime() < today);
    return [
      ...(now.length ? [{ key: 'today' as const, data: now }] : []),
      ...(before.length ? [{ key: 'earlier' as const, data: before }] : []),
    ];
  }, [items]);

  const open = (n: AppNotification) => {
    closeOpenSwipeRow();
    if (!n.read) markRead.mutate([n.id]);
    const route = n.route && n.route.startsWith('/') ? n.route : null;
    if (route === '/') router.navigate('/');
    else if (route) router.push(route as Href);
  };

  const switchBox = (b: NotificationBox) => {
    closeOpenSwipeRow();
    setBox(b);
  };

  // ── swipe actions (each one can be undone from the toast)
  const archiveOne = (n: AppNotification) => {
    archive.mutate({ ids: [n.id], from: 'inbox', archived: true });
    showUndo({ message: t.notifications.toastArchived, icon: 'archive', onUndo: () => archive.mutate({ ids: [n.id], from: 'archived', archived: false }) });
  };
  const unarchiveOne = (n: AppNotification) => {
    archive.mutate({ ids: [n.id], from: 'archived', archived: false });
    showUndo({ message: t.notifications.toastToInbox, icon: 'inbox', onUndo: () => archive.mutate({ ids: [n.id], from: 'inbox', archived: true }) });
  };
  const deleteOne = (n: AppNotification) => {
    const from = box;
    remove.mutate({ ids: [n.id], from });
    showUndo({ message: t.notifications.toastDeleted, icon: 'trash', onUndo: () => restore.mutate({ ids: [n.id], from, items: [n] }) });
  };

  const actionsFor = (n: AppNotification): SwipeAction[] => [
    box === 'inbox'
      ? { key: 'archive', label: t.notifications.archive, icon: 'archive', tone: 'gold', onPress: () => archiveOne(n) }
      : { key: 'unarchive', label: t.notifications.toInbox, icon: 'inbox', tone: 'violet', onPress: () => unarchiveOne(n) },
    { key: 'delete', label: t.common.delete, icon: 'trash', tone: 'danger', onPress: () => deleteOne(n) },
  ];

  const refresh = async () => {
    setRefreshing(true);
    await Promise.all([inbox.refetch(), archived.refetch(), rewards.refetch()]);
    setRefreshing(false);
  };

  const header = (
    <View>
      {box === 'inbox' && rewards.data ? <RewardsStrip rewards={rewards.data} /> : null}
      {box === 'archived' && items.length > 0 ? (
        <AppText variant="caption" color="faint" style={styles.caption}>
          {t.notifications.archivedHint}
        </AppText>
      ) : null}
    </View>
  );

  return (
    <View style={styles.root}>
      <GlowBackground variant="top" />
      <View style={[styles.column, { paddingTop: insets.top + 8 }]}>
        <TopBar
          title={t.notifications.title}
          right={
            box === 'inbox' && unread > 0 ? (
              <PressableScale onPress={() => markRead.mutate('all')} accessibilityRole="button" hitSlop={10}>
                <AppText variant="label" color="pink" numberOfLines={1} maxScale={FONT_CAP_TIGHT}>
                  {t.notifications.markAllRead}
                </AppText>
              </PressableScale>
            ) : undefined
          }
        />
        <View style={styles.tabs}>
          <Segmented
            size="sm"
            value={box}
            onChange={switchBox}
            options={[
              { value: 'inbox', label: t.notifications.inbox, count: unread > 0 ? unread : undefined },
              { value: 'archived', label: t.notifications.archivedTab, count: archivedCount },
            ]}
          />
        </View>
      </View>
      {list.isLoading ? (
        <View style={styles.loading}>
          <BrandLoader size={72} />
        </View>
      ) : (
        <SectionList
          key={box}
          sections={sections}
          keyExtractor={(n) => n.id}
          stickySectionHeadersEnabled={false}
          onScrollBeginDrag={closeOpenSwipeRow}
          contentContainerStyle={[styles.column, styles.list, { paddingBottom: insets.bottom + 96 }, !sections.length && { flexGrow: 1 }]}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={() => void refresh()} tintColor={colors.pink} colors={[colors.pink]} progressBackgroundColor={colors.surfaceRaised} />
          }
          ListHeaderComponent={header}
          renderSectionHeader={({ section }) => (
            <AppText variant="label" color="muted" style={styles.sectionTitle}>
              {t.notifications[section.key]}
            </AppText>
          )}
          renderItem={({ item, index }) => (
            <Animated.View
              entering={reduceMotion ? undefined : enterUp(Math.min(index, 6) * 60)}
              exiting={reduceMotion ? undefined : FadeOut.duration(150)}
              layout={reduceMotion ? undefined : LinearTransition.duration(220)}
            >
              <SwipeRow actions={actionsFor(item)}>
                {(a11y) =>
                  item.kind === 'admin' && item.imageUrl ? (
                    <ImageCard n={item} dim={box === 'archived'} a11y={a11y} onPress={() => open(item)} />
                  ) : (
                    <Row n={item} dim={box === 'archived'} a11y={a11y} onPress={() => open(item)} />
                  )
                }
              </SwipeRow>
            </Animated.View>
          )}
          ItemSeparatorComponent={() => <View style={{ height: spacing.md }} />}
          ListEmptyComponent={box === 'inbox' ? <Empty /> : <EmptyArchive onBack={() => switchBox('inbox')} />}
          showsVerticalScrollIndicator={false}
        />
      )}
      <UndoToastHost />
    </View>
  );
}

// ───────────────────────────────────────────── rewards strip
const RewardsStrip = ({ rewards }: { rewards: Rewards }) => {
  const t = useT().notifications;
  const chips: React.ReactNode[] = rewards.vouchers.map((v) => (
    <PressableScale key={v.id} onPress={() => router.push('/create/templates')} style={[styles.chip, styles.chipGold]} accessibilityRole="button">
      <View style={[styles.chipIcon, { backgroundColor: tint(colors.gold, 0.16) }]}>
        <AppText variant="label" style={{ color: colors.gold }}>
          %
        </AppText>
      </View>
      <View>
        <AppText variant="label">{t.voucherNext(v.label)}</AppText>
        <AppText variant="caption" style={{ color: colors.gold }}>
          {t.daysLeft(daysLeft(v.expiresAt))}
        </AppText>
      </View>
    </PressableScale>
  ));
  if (rewards.freeVideos > 0) {
    chips.push(
      <PressableScale key="free" onPress={() => router.push('/create/templates')} style={[styles.chip, styles.chipGreen]} accessibilityRole="button">
        <View style={[styles.chipIcon, { backgroundColor: tint(colors.success, 0.16) }]}>
          <Icon name="film" size={16} color={colors.success} />
        </View>
        <View>
          <AppText variant="label">{t.freeVideos(rewards.freeVideos)}</AppText>
          <AppText variant="caption" style={{ color: colors.success }}>
            {t.readyToUse}
          </AppText>
        </View>
      </PressableScale>,
    );
  }
  if (!chips.length) return null;
  return (
    <View style={styles.rewards}>
      <AppText variant="label" color="muted" style={styles.sectionTitle}>
        {t.yourRewards}
      </AppText>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}>
        {chips}
      </ScrollView>
    </View>
  );
};

// ───────────────────────────────────────────── items
const UnreadDot = () => <View style={styles.dot} accessibilityLabel={useT().notifications.unread} />;

type ItemProps = { n: AppNotification; dim: boolean; a11y: SwipeA11y; onPress: () => void };

const ImageCard = ({ n, dim, a11y, onPress }: ItemProps) => {
  const t = useT().notifications;
  const unread = !n.read && !dim;
  return (
    <PressableScale
      onPress={onPress}
      style={styles.imageCard}
      accessibilityRole="button"
      accessibilityLabel={`${n.title}. ${n.body}`}
      accessibilityHint={t.swipeHint}
      {...a11y}
    >
      <Image source={{ uri: n.imageUrl ?? undefined }} style={StyleSheet.absoluteFill} contentFit="cover" transition={200} />
      <LinearGradient colors={['rgba(10,10,15,0)', 'rgba(10,10,15,0.55)', 'rgba(10,10,15,0.92)']} locations={[0, 0.45, 1]} style={StyleSheet.absoluteFill} />
      <View style={styles.imageTop}>
        {unread ? (
          <View style={styles.newPill}>
            <AppText variant="micro" maxScale={1.1} style={{ color: colors.ink }}>
              {t.new}
            </AppText>
          </View>
        ) : (
          <View />
        )}
        <View style={styles.timeRow}>
          <AppText variant="caption" color="textSecondary" maxScale={FONT_CAP_TIGHT}>
            {timeAgo(n.createdAt)}
          </AppText>
          {unread ? <UnreadDot /> : null}
        </View>
      </View>
      <View style={styles.imageText}>
        <AppText variant="title" style={styles.imageTitle} numberOfLines={2}>
          {n.title}
        </AppText>
        {n.body ? (
          <AppText variant="bodySm" color="textSecondary" numberOfLines={2}>
            {n.body}
          </AppText>
        ) : null}
        {n.route ? (
          <View style={styles.openRow}>
            <AppText variant="label" color="pinkSoft">
              {t.open}
            </AppText>
            <Icon name="chevronRight" size={14} color={colors.pinkSoft} />
          </View>
        ) : null}
      </View>
      {dim ? <View pointerEvents="none" style={styles.dim} /> : null}
    </PressableScale>
  );
};

const Row = ({ n, dim, a11y, onPress }: ItemProps) => {
  const t = useT().notifications;
  const k = KIND[n.kind] ?? KIND.admin;
  const unread = !n.read && !dim;
  return (
    <PressableScale
      onPress={onPress}
      style={[styles.row, unread && styles.rowUnread]}
      accessibilityRole="button"
      accessibilityLabel={`${unread ? `${t.unread}. ` : ''}${n.title}. ${n.body}`}
      accessibilityHint={t.swipeHint}
      {...a11y}
    >
      <View style={[styles.tile, { backgroundColor: tint(k.color, 0.14), borderColor: tint(k.color, 0.35) }]}>
        <Icon name={k.icon} size={20} color={k.color} strokeWidth={2.2} />
      </View>
      <View style={styles.rowText}>
        <AppText variant="label" style={styles.rowTitle} numberOfLines={2}>
          {n.title}
        </AppText>
        {n.body ? (
          <AppText variant="bodySm" color="muted" numberOfLines={3}>
            {n.body}
          </AppText>
        ) : null}
      </View>
      <View style={styles.rowMeta}>
        <AppText variant="caption" color="faint">
          {timeAgo(n.createdAt)}
        </AppText>
        {unread ? <UnreadDot /> : null}
      </View>
      {dim ? <View pointerEvents="none" style={styles.dim} /> : null}
    </PressableScale>
  );
};

const Empty = () => {
  const t = useT().notifications;
  return (
    <View style={styles.empty}>
      <Lottie name="bell" style={styles.emptyArt} />
      <AppText variant="h3" align="center">
        {t.emptyTitle}
      </AppText>
      <AppText variant="bodySm" color="muted" align="center" style={styles.emptyText}>
        {t.emptyBody}
      </AppText>
      <Button label={t.makeVideo} onPress={() => router.push('/create/templates')} style={styles.emptyCta} />
    </View>
  );
};

/** Desigma N13. */
const EmptyArchive = ({ onBack }: { onBack: () => void }) => {
  const t = useT().notifications;
  return (
    <View style={styles.empty}>
      <View style={styles.archiveHalo}>
        <View style={styles.archiveCircle}>
          <Icon name="archive" size={44} color="#B39DFF" strokeWidth={1.6} />
        </View>
        <View style={[styles.spark, { top: 6, right: 14, backgroundColor: colors.gold }]} />
        <View style={[styles.spark, { bottom: 30, left: 4, width: 8, height: 8, backgroundColor: colors.pinkSoft }]} />
      </View>
      <AppText variant="h3" align="center">
        {t.emptyArchiveTitle}
      </AppText>
      <AppText variant="bodySm" color="muted" align="center" style={styles.emptyText}>
        {t.emptyArchiveBody}
      </AppText>
      <Button
        label={t.backToInbox}
        variant="glass"
        icon={<Icon name="inbox" size={20} />}
        onPress={onBack}
        style={styles.emptyCta}
      />
    </View>
  );
};

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  // Tablets / open foldables: one centred column.
  column: { width: '100%', maxWidth: MAX_CONTENT_W, alignSelf: 'center' },
  tabs: { paddingHorizontal: screenPadding, paddingTop: spacing.md },
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  list: { paddingHorizontal: screenPadding, paddingTop: spacing.xs },
  sectionTitle: { marginTop: spacing.lg, marginBottom: spacing.md },
  caption: { marginTop: spacing.lg },
  rewards: { marginHorizontal: -screenPadding },
  chips: { paddingHorizontal: screenPadding, gap: spacing.sm },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm + 2,
    paddingVertical: spacing.sm + 2,
    paddingLeft: spacing.md,
    paddingRight: spacing.lg,
    borderRadius: radius.lg,
    borderWidth: 1,
  },
  chipGold: { backgroundColor: 'rgba(255,200,87,0.08)', borderColor: 'rgba(255,200,87,0.4)' },
  chipGreen: { backgroundColor: 'rgba(43,217,124,0.08)', borderColor: 'rgba(43,217,124,0.4)' },
  chipIcon: { width: 30, height: 30, borderRadius: radius.sm, alignItems: 'center', justifyContent: 'center' },
  // minHeight: a long title / body at a big font size makes the card taller instead of being cut off.
  imageCard: { minHeight: 172, borderRadius: radius.xl, overflow: 'hidden', backgroundColor: gradients.collection[0], justifyContent: 'space-between' },
  imageTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: spacing.md },
  newPill: { backgroundColor: colors.text, borderRadius: radius.pill, paddingHorizontal: spacing.sm + 2, paddingVertical: 3 },
  timeRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  imageText: { paddingHorizontal: spacing.lg, paddingBottom: spacing.md, gap: 2 },
  imageTitle: { fontFamily: fonts.bold, fontSize: 18 },
  openRow: { flexDirection: 'row', alignItems: 'center', gap: 2, marginTop: spacing.xs },
  row: {
    flexDirection: 'row',
    gap: spacing.md,
    padding: spacing.md + 2,
    borderRadius: radius.xl,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  rowUnread: { backgroundColor: colors.surfaceRaised, borderColor: colors.borderStrong },
  // Archived cards: a dark veil instead of opacity, so the action tiles under the card never show through it.
  dim: { ...StyleSheet.absoluteFill, borderRadius: radius.xl, backgroundColor: 'rgba(10,10,15,0.3)' },
  tile: { width: 44, height: 44, borderRadius: radius.md, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  rowText: { flex: 1, gap: 2 },
  rowTitle: { fontSize: 15 },
  rowMeta: { alignItems: 'flex-end', gap: spacing.md, minWidth: 34 },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.pink },
  // No extra bottom padding: the list already keeps room at the bottom, so the empty inbox doesn't scroll.
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: spacing.xl },
  emptyArt: { width: 150, height: 150, marginBottom: spacing.md },
  emptyText: { marginTop: spacing.xs, maxWidth: 290 },
  emptyCta: { marginTop: spacing.xxl, alignSelf: 'stretch' },
  archiveHalo: {
    width: 148,
    height: 148,
    borderRadius: 74,
    backgroundColor: 'rgba(124,92,255,0.10)',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.xl,
  },
  archiveCircle: {
    width: 104,
    height: 104,
    borderRadius: 52,
    backgroundColor: 'rgba(124,92,255,0.14)',
    borderWidth: 1,
    borderColor: 'rgba(124,92,255,0.35)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  spark: { position: 'absolute', width: 10, height: 10, borderRadius: 5 },
});
