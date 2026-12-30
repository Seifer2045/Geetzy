import { getSupabase } from '@/auth/supabase';
import { env } from '@/config/env';
import { getAppLanguage, getT } from '@/i18n';
import type {
  Billing, Category, Checkout, CreateGiftInput, DeviceInput, Gift, LibraryItem, Me, NotificationBox, NotificationsPage, Popup, Rewards, ScratchResult, SongDraft, SubscribeInput,
  OnboardingInput, PhoneLogin, PhoneLoginInput, SongDraftInput, Template, TemplateQuery, UpdateMeInput, VerifyCheckoutInput,
} from './types';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    /** Machine-readable reason (X-Error-Code), e.g. "insufficient_credits". */
    readonly code: string | null = null,
  ) {
    super(message);
  }
}

/** The Supabase login token, so the backend knows who is calling. */
const authHeader = async (): Promise<Record<string, string>> => {
  if (!env.realAuth) return {};
  const { data } = await getSupabase().auth.getSession();
  const token = data.session?.access_token;
  return token ? { Authorization: `Bearer ${token}` } : {};
};

/** FastAPI errors look like {"detail": "..."}; show that text to the user. */
const errorMessage = async (res: Response) => {
  const text = await res.text();
  try {
    const detail = (JSON.parse(text) as { detail?: unknown }).detail;
    if (typeof detail === 'string') return detail;
  } catch {
    // not JSON
  }
  return text || getT().common.requestFailed(res.status);
};

const request = async <T>(path: string, init?: RequestInit, signedIn = true): Promise<T> => {
  const res = await fetch(`${env.apiUrl}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      // Signed-in calls only: the server writes its messages (errors, voucher labels) in the app language. The public
      // catalogue stays without it so the CDN keeps one shared copy.
      ...(signedIn ? { ...(await authHeader()), 'Accept-Language': getAppLanguage(), ...(env.credits ? { 'X-Geetzy-Billing': 'credits' } : {}) } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) throw new ApiError(await errorMessage(res), res.status, res.headers.get('X-Error-Code'));
  return (await res.json()) as T;
};

/**
 * The public catalogue (templates, Home list, categories) is the same for everyone: sent WITHOUT the login token so
 * Vercel's CDN can answer it from its Mumbai cache instead of running the server (the API sets Cache-Control).
 */
const publicGet = <T>(path: string) => request<T>(path, undefined, false);

const qs = (params: Record<string, string | undefined>) => {
  const entries = Object.entries(params).filter((e): e is [string, string] => Boolean(e[1]));
  return entries.length ? `?${new URLSearchParams(entries).toString()}` : '';
};

/** Real backend (FastAPI on Vercel). Same shape as mockApi. */
export const httpApi = {
  listTemplates: (q: TemplateQuery = {}) =>
    publicGet<Template[]>(`/templates${qs({ occasion: q.occasion, category: q.category, style: q.style, q: q.q, limit: '200' })}`),
  listCategories: () => publicGet<Category[]>('/categories'),
  getTemplate: (id: string) => publicGet<Template>(`/templates/${id}`),
  /** The admin's Home list (order + tags). A server from before the list existed has no /home: show trending ones. */
  home: async (): Promise<Template[]> => {
    try {
      return await publicGet<Template[]>('/home');
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        return (await publicGet<Template[]>('/templates')).filter((t) => t.trending);
      }
      throw e;
    }
  },
  createGift: (input: CreateGiftInput) => request<Gift>('/gifts', { method: 'POST', body: JSON.stringify(input) }),
  /** Makes the user's personal song (one per create flow). Takes ~30 s, so no timeout is set here. */
  makeSongDraft: (input: SongDraftInput) => request<SongDraft>('/songs/draft', { method: 'POST', body: JSON.stringify(input) }),
  getGift: (id: string) => request<Gift>(`/gifts/${id}`),
  verifyPayment: (giftId: string) => request<Gift>('/payments/verify', { method: 'POST', body: JSON.stringify({ giftId }) }),
  getBilling: () => request<Billing>('/billing'),
  /** Prepares the plan at Razorpay; the app then opens the checkout for it. */
  subscribe: (input: SubscribeInput) => request<Checkout>('/billing/subscribe', { method: 'POST', body: JSON.stringify(input) }),
  verifyCheckout: (input: VerifyCheckoutInput) => request<Billing>('/billing/verify', { method: 'POST', body: JSON.stringify(input) }),
  cancelPlan: () => request<Billing>('/billing/cancel', { method: 'POST' }),
  listLibrary: () => request<LibraryItem[]>('/library'),
  /** Signed out: no token, but the error text should be in the app language. */
  phoneLogin: (input: PhoneLoginInput) =>
    request<PhoneLogin>('/auth/phone', { method: 'POST', body: JSON.stringify(input), headers: { 'Accept-Language': getAppLanguage() } }, false),
  deleteAccount: () => request<{ ok: boolean }>('/me', { method: 'DELETE' }),
  getMe: () => request<Me>('/me'),
  updateMe: (patch: UpdateMeInput) => request<Me>('/me', { method: 'PATCH', body: JSON.stringify(patch) }),
  completeOnboarding: (input: OnboardingInput) => request<Me>('/me/onboarding', { method: 'POST', body: JSON.stringify(input) }),

  // Notifications. A server from before notifications (404) = an empty inbox, no pop-ups: the app keeps working.
  registerDevice: (input: DeviceInput) => request<{ ok: boolean }>('/devices', { method: 'POST', body: JSON.stringify(input) }),
  unregisterDevice: (token: string) => request<{ ok: boolean }>(`/devices/${encodeURIComponent(token)}`, { method: 'DELETE' }),
  listNotifications: (box: NotificationBox = 'inbox', before?: string) =>
    orEmpty(request<NotificationsPage>(`/notifications${qs({ box: box === 'inbox' ? undefined : box, before })}`), {
      items: [],
      unreadCount: 0,
      archivedCount: 0,
    }),
  archiveNotifications: (ids: string[], archived = true) =>
    request<{ ok: boolean }>('/notifications/archive', { method: 'POST', body: JSON.stringify({ ids, archived }) }),
  deleteNotifications: (ids: string[]) =>
    request<{ ok: boolean }>('/notifications/delete', { method: 'POST', body: JSON.stringify({ ids }) }),
  /** The "Undo" after a delete. */
  restoreNotifications: (ids: string[]) =>
    request<{ ok: boolean }>('/notifications/restore', { method: 'POST', body: JSON.stringify({ ids }) }),
  markNotificationsRead: (ids: string[] | 'all') =>
    request<{ ok: boolean }>('/notifications/read', { method: 'POST', body: JSON.stringify(ids === 'all' ? { all: true } : { ids }) }),
  listPopups: (appVersion: string | null) => orEmpty(request<Popup[]>(`/popups${qs({ appVersion: appVersion ?? undefined })}`), []),
  popupSeen: (id: string) => request<{ ok: boolean }>(`/popups/${id}/seen`, { method: 'POST' }),
  closePopup: (id: string) => request<{ ok: boolean }>(`/popups/${id}/close`, { method: 'POST' }),
  scratch: (id: string) => request<ScratchResult>(`/popups/${id}/scratch`, { method: 'POST' }),
  getRewards: () => orEmpty(request<Rewards>('/rewards'), { freeVideos: 0, unlimitedUntil: null, vouchers: [] }),
};

/** An endpoint the server does not have yet (404) gives `empty` instead of an error. */
async function orEmpty<T>(call: Promise<T>, empty: T): Promise<T> {
  try {
    return await call;
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return empty;
    throw e;
  }
}
