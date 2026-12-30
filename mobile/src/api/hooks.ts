import { useEffect, useRef } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { env } from '@/config/env';
import { api } from './client';
import type { AppNotification, CreateGiftInput, NotificationBox, NotificationsPage, OnboardingInput, SongDraftInput, Template, TemplateQuery } from './types';
import { useAuthStore } from '@/store/auth';
import { useSettings, type AppLanguage } from '@/store/settings';

export const queryKeys = {
  templates: (q: TemplateQuery) => ['templates', q] as const,
  template: (id: string) => ['template', id] as const,
  categories: ['categories', 'all'] as const,
  home: ['home'] as const,
  gift: (id: string) => ['gift', id] as const,
  library: ['library'] as const,
  me: (userId: string) => ['me', userId] as const,
};

/** The catalogue changes only when the admin publishes, so it stays fresh for 5 minutes (and is kept on the phone). */
export const CATALOGUE_STALE_MS = 5 * 60_000;
const ALL_TEMPLATES: TemplateQuery = {};

/** Same matching as the server's /templates filters (category slug, occasion, style, name/tag search). */
export const filterTemplates = (list: Template[], q: TemplateQuery): Template[] => {
  const text = (q.q ?? '').trim().toLowerCase();
  if (!q.category && !q.occasion && !q.style && !text) return list;
  return list.filter(
    (t) =>
      (!q.category || (t.category ?? t.occasion) === q.category) &&
      (!q.occasion || t.occasion === q.occasion) &&
      (!q.style || t.style === q.style) &&
      (!text || t.name.toLowerCase().includes(text) || t.tags.some((tag) => tag.toLowerCase().includes(text))),
  );
};

/**
 * Templates, filtered on the phone: ONE request loads the whole catalogue and every chip / search letter filters it
 * instantly (before, each one was a new ~1 s server call). Explore, the Create list and Home share that request.
 */
export const useTemplates = (q: TemplateQuery = {}) =>
  useQuery({
    queryKey: queryKeys.templates(ALL_TEMPLATES),
    queryFn: () => api.listTemplates(ALL_TEMPLATES),
    staleTime: CATALOGUE_STALE_MS,
    select: (list: Template[]) => filterTemplates(list, q),
  });

/** The Home grid: templates in the admin's order, each with its tag. */
export const useHome = () => useQuery({ queryKey: queryKeys.home, queryFn: () => api.home(), staleTime: CATALOGUE_STALE_MS });

/** Categories the admin manages (order included). Cached for 5 minutes. */
export const useCategories = () =>
  useQuery({ queryKey: queryKeys.categories, queryFn: () => api.listCategories(), staleTime: 5 * 60_000 });

export const useTemplate = (id: string | undefined) =>
  useQuery({ queryKey: queryKeys.template(id ?? ''), queryFn: () => api.getTemplate(id ?? ''), enabled: Boolean(id) });

/** Real generation takes ~1 min, so poll the server gently; the mock is instant. */
const POLL_MS = env.useMock ? 700 : 3000;

/** Polls while the gift is being made, and after payment until the HD video exists. */
export const useGift = (id: string | undefined) =>
  useQuery({
    queryKey: queryKeys.gift(id ?? ''),
    queryFn: () => api.getGift(id ?? ''),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const g = query.state.data;
      if (!g) return POLL_MS;
      const finished = g.status === 'failed' || g.status === 'preview_ready' || (g.status === 'paid' && Boolean(g.hdUrl));
      return finished ? false : POLL_MS;
    },
  });

export const useDeleteAccount = () => useMutation({ mutationFn: () => api.deleteAccount() });

export const useLibrary = () => useQuery({ queryKey: queryKeys.library, queryFn: () => api.listLibrary() });

/** Credits + plan. Off (no request, no data) in builds without credits. */
export const billingKey = ['billing'] as const;
export const useBilling = () => {
  const userId = useAuthStore((s) => s.user?.id) ?? '';
  return useQuery({ queryKey: [...billingKey, userId], queryFn: () => api.getBilling(), enabled: env.credits && Boolean(userId), staleTime: 60_000 });
};

export const useCancelPlan = () => {
  const qc = useQueryClient();
  return useMutation({ mutationFn: () => api.cancelPlan(), onSuccess: (b) => qc.setQueriesData({ queryKey: billingKey }, b) });
};

export const useCreateGift = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateGiftInput) => api.createGift(input),
    onSuccess: (gift) => {
      qc.setQueryData(queryKeys.gift(gift.id), gift);
      void qc.invalidateQueries({ queryKey: queryKeys.library });
      void qc.invalidateQueries({ queryKey: billingKey }); // the video used credits or the free one
      void qc.invalidateQueries({ queryKey: ['me'] }); // a "For me" gift may have saved the user's date
    },
  });
};

/** The user's own name + saved dates ("For me" videos). Fails quietly: the screen then uses the login name. */
export const useMe = () => {
  const userId = useAuthStore((s) => s.user?.id) ?? '';
  return useQuery({ queryKey: queryKeys.me(userId), queryFn: () => api.getMe(), enabled: Boolean(userId), staleTime: 5 * 60_000, retry: 1 });
};

/** "Make my song": one personal song per create flow. */
export const useMakeSongDraft = () => useMutation({ mutationFn: (input: SongDraftInput) => api.makeSongDraft(input) });

export const useVerifyPayment = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (giftId: string) => api.verifyPayment(giftId),
    onSuccess: (gift) => {
      qc.setQueryData(queryKeys.gift(gift.id), gift);
      // Also re-read it from the server, so the preview screen never stays on "pay" after a successful unlock.
      void qc.invalidateQueries({ queryKey: queryKeys.gift(gift.id) });
      void qc.invalidateQueries({ queryKey: queryKeys.library });
      void qc.invalidateQueries({ queryKey: ['rewards'] }); // a voucher or free video may have been used
    },
  });
};

// ───────────────────────────────────────────── notifications
export const notificationKeys = {
  all: ['notifications'] as const,
  inbox: (userId: string, box: NotificationBox = 'inbox') => ['notifications', userId, box] as const,
  rewards: (userId: string) => ['rewards', userId] as const,
};

const useUserId = () => useAuthStore((s) => s.user?.id) ?? '';

/** One list of the Notifications screen (Inbox or Archived) + the counts. The inbox refreshes every 2 minutes. */
export const useNotifications = (box: NotificationBox = 'inbox') => {
  const userId = useUserId();
  return useQuery({
    queryKey: notificationKeys.inbox(userId, box),
    queryFn: () => api.listNotifications(box),
    enabled: Boolean(userId),
    refetchInterval: box === 'inbox' ? 2 * 60_000 : false,
    staleTime: 30_000,
  });
};

/** The bell badge on Home: unread items in the inbox (archived ones never count). */
export const useUnreadCount = () => useNotifications('inbox').data?.unreadCount ?? 0;

const unreadOf = (items: AppNotification[]) => items.filter((n) => !n.read).length;

/** Marks rows read on the server; the list shows them read at once (optimistic). */
export const useMarkRead = () => {
  const qc = useQueryClient();
  const userId = useUserId();
  return useMutation({
    mutationFn: (ids: string[] | 'all') => api.markNotificationsRead(ids),
    onMutate: (ids) => {
      const key = notificationKeys.inbox(userId, 'inbox');
      const page = qc.getQueryData<NotificationsPage>(key);
      if (!page) return;
      const items = page.items.map((n) => (ids === 'all' || ids.includes(n.id) ? { ...n, read: true } : n));
      qc.setQueryData<NotificationsPage>(key, { ...page, items, unreadCount: unreadOf(items) });
    },
    onSettled: () => void qc.invalidateQueries({ queryKey: notificationKeys.all }),
  });
};

type BoxMove = { ids: string[]; from: NotificationBox };

/**
 * Optimistic list change shared by archive / move to inbox / delete / restore: the cards leave (or come back to) the
 * list on screen at once, the server call runs behind, and both tabs refresh afterwards. On an error the lists go back.
 */
const useInboxChange = <V extends BoxMove>(
  call: (v: V) => Promise<unknown>,
  change: (page: NotificationsPage, v: V) => NotificationsPage,
) => {
  const qc = useQueryClient();
  const userId = useUserId();
  return useMutation({
    mutationFn: call,
    onMutate: async (v: V) => {
      const key = notificationKeys.inbox(userId, v.from);
      await qc.cancelQueries({ queryKey: key });
      const before = qc.getQueryData<NotificationsPage>(key);
      if (before) qc.setQueryData<NotificationsPage>(key, change(before, v));
      return { key, before };
    },
    onError: (_e, _v, ctx) => {
      if (ctx?.before) qc.setQueryData(ctx.key, ctx.before);
    },
    onSettled: () => void qc.invalidateQueries({ queryKey: notificationKeys.all }),
  });
};

const without = (page: NotificationsPage, box: NotificationBox, ids: string[], archivedDelta: number): NotificationsPage => {
  const items = page.items.filter((n) => !ids.includes(n.id));
  return {
    items,
    unreadCount: box === 'inbox' ? unreadOf(items) : page.unreadCount,
    archivedCount: Math.max(0, (page.archivedCount ?? 0) + archivedDelta),
  };
};

/** Archive (from the inbox) or move back to the inbox (from Archived). */
export const useArchiveNotifications = () =>
  useInboxChange<BoxMove & { archived: boolean }>(
    (v) => api.archiveNotifications(v.ids, v.archived),
    (page, v) => without(page, v.from, v.ids, v.archived ? v.ids.length : -v.ids.length),
  );

/** Soft delete; the toast's Undo calls useRestoreNotifications. */
export const useDeleteNotifications = () =>
  useInboxChange<BoxMove>(
    (v) => api.deleteNotifications(v.ids),
    (page, v) => without(page, v.from, v.ids, v.from === 'archived' ? -v.ids.length : 0),
  );

/** Undo a delete: the card comes back where it was (the refresh after puts it in its place). */
export const useRestoreNotifications = () =>
  useInboxChange<BoxMove & { items: AppNotification[] }>(
    (v) => api.restoreNotifications(v.ids),
    (page, v) => {
      const items = [...page.items, ...v.items.filter((n) => !page.items.some((m) => m.id === n.id))].sort(
        (a, b) => b.createdAt.localeCompare(a.createdAt),
      );
      return {
        ...page,
        items,
        unreadCount: v.from === 'inbox' ? unreadOf(items) : page.unreadCount,
        archivedCount: (page.archivedCount ?? 0) + (v.from === 'archived' ? v.items.length : 0),
      };
    },
  );

/** Free HD videos + discount vouchers (the "Your rewards" strip). */
export const useRewards = () => {
  const userId = useUserId();
  return useQuery({ queryKey: notificationKeys.rewards(userId), queryFn: () => api.getRewards(), enabled: Boolean(userId), staleTime: 60_000 });
};

/** The user's name as they confirmed it in onboarding (else the name from the login). */
export const useDisplayName = () => {
  const me = useMe();
  const authName = useAuthStore((s) => s.user?.name) ?? '';
  return me.data?.name || authName;
};

/** Onboarding screen: saves name + date of birth + app language once, then the app opens Home. */
export const useCompleteOnboarding = () => {
  const qc = useQueryClient();
  const userId = useUserId();
  const markOnboarded = useSettings((s) => s.markOnboarded);
  return useMutation({
    mutationFn: (input: OnboardingInput) => api.completeOnboarding(input),
    onSuccess: (me) => {
      qc.setQueryData(queryKeys.me(userId), me);
      markOnboarded(userId);
    },
  });
};

/**
 * Whether the onboarding screen must show. 'wait' = a user never seen as onboarded on this phone and /me is still
 * loading. Only an explicit `onboarded: false` from the server sends the user there (old server / offline = let in).
 */
export const useOnboardingGate = (): 'ready' | 'wait' | 'onboard' => {
  const userId = useUserId();
  const me = useMe();
  const doneHere = useSettings((s) => (userId ? s.onboardedUsers.includes(userId) : false));
  const markOnboarded = useSettings((s) => s.markOnboarded);
  const server = me.data?.onboarded;
  useEffect(() => {
    if (server === true && userId && !doneHere) markOnboarded(userId);
  }, [server, userId, doneHere, markOnboarded]);
  if (!userId || doneHere) return 'ready';
  if (server === false) return 'onboard';
  if (me.isPending && me.fetchStatus !== 'idle') return 'wait';
  return 'ready';
};

/** Profile → Notifications switch. */
export const useSetPushEnabled = () => {
  const qc = useQueryClient();
  const userId = useUserId();
  return useMutation({
    mutationFn: (on: boolean) => api.updateMe({ pushEnabled: on }),
    onSuccess: (me) => qc.setQueryData(queryKeys.me(userId), me),
  });
};

/**
 * Keeps the profile's app language (pushes and server texts use it) equal to the phone's choice. The phone wins: a
 * language picked on the login screen or in Profile reaches the server here. Servers without the field are left alone.
 */
export const useSyncAppLanguage = () => {
  const qc = useQueryClient();
  const userId = useUserId();
  const me = useMe();
  const lang = useSettings((s) => s.appLanguage);
  const serverLang = me.data?.appLanguage;
  const save = useMutation({
    mutationFn: (appLanguage: AppLanguage) => api.updateMe({ appLanguage }),
    onSuccess: (data) => qc.setQueryData(queryKeys.me(userId), data),
  });
  const { mutate } = save;
  const tried = useRef<AppLanguage | null>(null); // one try per choice (no retry loop when offline; next app start tries again)
  useEffect(() => {
    if (serverLang === undefined || serverLang === lang || tried.current === lang) return;
    tried.current = lang;
    mutate(lang);
  }, [serverLang, lang, mutate]);
};
