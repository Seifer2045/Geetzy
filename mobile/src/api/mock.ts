import type { AppLanguage } from '@/store/settings';
import type {
  AppNotification, Billing, Category, Checkout, CreditEntry, CreateGiftInput, DateKind, DeviceInput, Gift, GiftStatus, LibraryItem, Me, MyDate, NotificationBox, NotificationsPage, OnboardingInput, SubscribeInput, UpdateMeInput,
  Offer, PhoneLogin, PhoneLoginInput, Popup, Rewards, ScratchResult, SongDraft, SongDraftInput, Template, TemplateQuery, TemplateTag, VerifyCheckoutInput, Voucher,
} from './types';
import { MOCK_OTP, isTestPhone } from '@/auth/phone';
import { OCCASIONS } from '@/constants/catalog';
import { env } from '@/config/env';
import { getT } from '@/i18n';
import { libraryItems, templates } from './mockData';

const delay = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Simulated generation time for a gift (the real one is ~1–2 min). */
const JOB_MS = 14_000;

type StoredGift = Omit<Gift, 'status' | 'progress'> & { startedAt: number; paid: boolean };
const gifts = new Map<string, StoredGift>();

// ───────────── credits (mock): same rules as the server, kept in memory
const wallet = { credits: 0, freeVideo: true, trialAvailable: true, plan: null as Billing['plan'], history: [] as CreditEntry[] };
const inDays = (d: number) => new Date(Date.now() + d * 86_400_000).toISOString();
const note = (kind: CreditEntry['kind'], delta: number) =>
  wallet.history.unshift({ id: String(wallet.history.length + 1), kind, delta, createdAt: new Date().toISOString() });
let giftSeq = 2000;
const madeDrafts = new Set<string>();
const myDates: Partial<Record<DateKind, MyDate>> = {};

// ───────────── notifications (mock): a small inbox, three pop-ups, vouchers won on the scratch card
const ago = (min: number) => new Date(Date.now() - min * 60_000).toISOString();
/** Soft-deleted inbox rows (Undo clears them), like `notifications.deleted_at` on the server. */
const deletedNotes = new Set<string>();
const inbox: AppNotification[] = [
  {
    id: 'N-3', kind: 'admin', title: 'Diwali templates are live', body: 'Festive songs with your photos. Make one for the family.',
    imageUrl: 'https://images.unsplash.com/photo-1605810230434-7631ac76ec81?w=900&h=450&fit=crop', route: '/create/templates',
    giftId: null, read: false, createdAt: ago(35),
  },
  {
    id: 'N-2', kind: 'video_failed', title: 'We could not make Aman\u2019s song video', body: 'Something went wrong. You were not charged. Tap to try again.',
    imageUrl: null, route: '/library', giftId: null, read: true, createdAt: ago(60 * 26),
  },
  {
    id: 'N-1', kind: 'admin', title: 'Welcome to Geetzy', body: 'Pick a template, add 3 photos and we make the song.',
    imageUrl: null, route: '/', giftId: null, read: true, createdAt: ago(60 * 24 * 4),
  },
];
const readyNotified = new Set<string>();
let pushEnabled = true;
let appLanguage: AppLanguage = 'en';
// Onboarding: mock mode starts not onboarded, so the screen shows after login (until the JS reloads).
let myName = 'Rahul Sharma';
let birthDate: string | null = null;
let onboarded = false;
const closedPopups = new Set<string>();
const scratched = new Map<string, ScratchResult>();
const vouchers: Voucher[] = [];
const usedVouchers = new Set<string>();
const freeVideos = 0;
const popups: Popup[] = [
  {
    id: 'P-scratch', type: 'scratch', title: 'A gift from Geetzy', body: 'Scratch to see what you won.', imageUrl: null,
    ctaLabel: 'Use it now', ctaRoute: '/create/templates', endsAt: null, force: false, storeUrl: null, minVersion: null,
    scratch: { state: 'new', reward: null, prizeHint: '20% off your next video' },
  },
  {
    id: 'P-info', type: 'info', title: 'Festive templates are live',
    body: 'Diwali, Holi and Karva Chauth designs with festive songs. Make one for your family.',
    imageUrl: 'https://images.unsplash.com/photo-1605810230434-7631ac76ec81?w=800&h=500&fit=crop', ctaLabel: 'Explore templates',
    ctaRoute: '/explore', endsAt: null, force: false, storeUrl: null, minVersion: null, scratch: null,
  },
  {
    id: 'P-update', type: 'update', title: 'A better Geetzy is here', body: 'Faster video making, new templates and fixes. Update to keep things smooth.',
    imageUrl: null, ctaLabel: null, ctaRoute: null, endsAt: null, force: false,
    storeUrl: 'https://play.google.com/store/apps/details?id=com.geetzy.app', minVersion: '9.0.0', scratch: null,
  },
];

/** Same rule as the server: the price drops to the highest tier at or below the voucher price. */
const voucherPrice = (price: number): Offer | null => {
  const v = vouchers.find((x) => !usedVouchers.has(x.id));
  if (!v || price <= 0) return null;
  const tiers = [29, 39, 49, 99];
  const target = v.percentOff ? Math.round((price * (100 - v.percentOff)) / 100) : Math.max(0, price - (v.amountOff ?? 0));
  const under = tiers.filter((t) => t <= target);
  const p = target <= 0 ? 0 : (under[under.length - 1] ?? tiers[0]!);
  return p < price ? { price: p, originalPrice: price, label: v.label, rewardId: v.id, expiresAt: v.expiresAt } : null;
};

const statusFor = (p: number): GiftStatus => {
  if (p < 0.08) return 'queued';
  if (p < 0.3) return 'writing_lyrics';
  if (p < 0.6) return 'composing';
  if (p < 1) return 'rendering';
  return 'preview_ready';
};

const materialize = (g: StoredGift): Gift => {
  const progress = Math.min(1, (Date.now() - g.startedAt) / JOB_MS);
  const status: GiftStatus = g.paid ? 'paid' : statusFor(progress);
  if (status === 'preview_ready' && !readyNotified.has(g.id)) {
    readyNotified.add(g.id);
    inbox.unshift({
      id: `N-${g.id}`, kind: 'video_ready', title: g.forSelf ? 'Your song video is ready' : `${g.recipientName}\u2019s song video is ready`,
      body: g.forSelf ? 'Tap to watch it and save it in HD.' : `Watch it now and send it to ${g.recipientName}.`, imageUrl: null,
      route: `/create/preview?giftId=${g.id}`, giftId: g.id, read: false, createdAt: new Date().toISOString(),
    });
  }
  return {
    ...g, progress, status, previewUrl: progress >= 1 ? 'mock://preview' : null, hdUrl: g.paid ? 'mock://hd' : null,
    offer: status === 'preview_ready' ? voucherPrice(g.price) : null,
  };
};

const findTemplate = (id: string) => templates.find((t) => t.id === id);

export const mockApi = {
  async listTemplates(query: TemplateQuery = {}): Promise<Template[]> {
    await delay(350);
    const q = query.q?.trim().toLowerCase();
    return templates.filter(
      (t) =>
        (!query.occasion || t.occasion === query.occasion) &&
        (!query.category || t.occasion === query.category) &&
        (!query.style || t.style === query.style) &&
        (!q || t.name.toLowerCase().includes(q) || t.tags.some((tag) => tag.toLowerCase().includes(q))),
    );
  },

  async listCategories(): Promise<Category[]> {
    await delay(200);
    return OCCASIONS.filter((o) => !o.soon).map((o) => ({
      id: o.id, slug: o.id, name: o.label, emoji: null, colors: o.colors,
    }));
  },

  /** Home grid: the trending mock templates, tagged like the admin would. */
  async home(): Promise<Template[]> {
    await delay(300);
    const TAGS: TemplateTag[] = [
      { name: 'Trending', tone: 'gold' },
      { name: 'New', tone: 'success' },
      { name: 'Amazing', tone: 'brand' },
      { name: 'Retro', tone: 'pink' },
    ];
    return templates.filter((t) => t.trending).map((t, i) => ({ ...t, tag: TAGS[i % (TAGS.length + 1)] ?? null }));
  },

  async getTemplate(id: string): Promise<Template> {
    await delay(250);
    const t = findTemplate(id);
    if (!t) throw new Error(`Template ${id} not found`);
    return t;
  },

  async createGift(input: CreateGiftInput): Promise<Gift> {
    await delay(500);
    const t = findTemplate(input.templateId);
    if (!t) throw new Error('Template not found');
    if (env.credits) {
      if (wallet.freeVideo) {
        wallet.freeVideo = false;
        note('free_video', 0);
      } else if (wallet.credits >= 50) {
        wallet.credits -= 50;
        note('video', -50);
      } else throw new Error('You do not have enough credits for this video.');
    }
    const id = `GFT-${++giftSeq}`;
    const stored: StoredGift = {
      id,
      templateId: t.id,
      templateName: t.name,
      occasion: t.occasion,
      recipientName: input.recipientName,
      senderName: input.forSelf ? '' : input.senderName,
      forSelf: Boolean(input.forSelf),
      createdAt: new Date().toISOString(),
      colors: t.colors,
      price: t.price,
      previewUrl: null,
      hdUrl: null,
      startedAt: Date.now(),
      paid: false,
    };
    gifts.set(id, stored);
    if (input.forSelf && input.saveMyDate && t.needsBirthday && input.birthDay && input.birthMonth) {
      myDates[t.dateKind ?? 'birthday'] = { day: input.birthDay, month: input.birthMonth, year: input.birthYear ?? null };
    }
    return materialize(stored);
  },

  /** Mock: a public sample track after a short wait, and the same "one song per flow" rule as the server. */
  async makeSongDraft(input: SongDraftInput): Promise<SongDraft> {
    await delay(2200);
    if (madeDrafts.has(input.draftId)) throw new Error('One song per video. Your song is ready; extra songs are coming soon.');
    madeDrafts.add(input.draftId);
    return { audioUrl: 'https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3', durationSec: 15, triesUsed: 1, triesLeft: 0 };
  },

  async getGift(id: string): Promise<Gift> {
    await delay(150);
    const g = gifts.get(id);
    if (!g) {
      // Seeded library items: treat as finished previews
      const lib = libraryItems.find((l) => l.giftId === id);
      const t = templates[0]!;
      return {
        id,
        templateId: t.id,
        templateName: lib?.subtitle.split('· ')[1] ?? t.name,
        occasion: 'birthday',
        recipientName: lib?.title.replace('For ', '') ?? 'Priya',
        senderName: 'Rahul',
        status: lib?.status === 'hd' ? 'paid' : 'preview_ready',
        progress: 1,
        createdAt: lib?.createdAt ?? new Date().toISOString(),
        previewUrl: 'mock://preview',
        hdUrl: lib?.status === 'hd' ? 'mock://hd' : null,
        colors: lib?.colors ?? t.colors,
        price: t.price,
      };
    }
    return materialize(g);
  },

  async getMe(): Promise<Me> {
    await delay(150);
    const dates = { ...myDates };
    if (birthDate && !dates.birthday) {
      const [y, m, d] = birthDate.split('-').map(Number);
      dates.birthday = { day: d ?? 1, month: m ?? 1, year: y ?? null };
    }
    return { name: myName, myDates: dates, pushEnabled, appLanguage, onboarded, birthDate };
  },

  async updateMe(patch: UpdateMeInput): Promise<Me> {
    await delay(200);
    if (patch.pushEnabled !== undefined) pushEnabled = patch.pushEnabled;
    if (patch.appLanguage !== undefined) appLanguage = patch.appLanguage;
    return mockApi.getMe();
  },

  async completeOnboarding(input: OnboardingInput): Promise<Me> {
    await delay(400);
    myName = input.name.trim().replace(/\s+/g, ' ');
    birthDate = input.birthDate;
    appLanguage = input.appLanguage;
    onboarded = true;
    return mockApi.getMe();
  },

  async registerDevice(_input: DeviceInput): Promise<{ ok: boolean }> {
    return { ok: true };
  },

  async unregisterDevice(_token: string): Promise<{ ok: boolean }> {
    return { ok: true };
  },

  async listNotifications(box: NotificationBox = 'inbox', _before?: string): Promise<NotificationsPage> {
    await delay(300);
    gifts.forEach((g) => materialize(g)); // adds "video ready" rows for finished mock gifts
    const live = inbox.filter((n) => !deletedNotes.has(n.id));
    const inInbox = live.filter((n) => !n.archived);
    const archived = live.filter((n) => n.archived);
    return {
      items: (box === 'inbox' ? inInbox : archived).map((n) => ({ ...n })),
      unreadCount: inInbox.filter((n) => !n.read).length,
      archivedCount: archived.length,
    };
  },

  async archiveNotifications(ids: string[], archived = true): Promise<{ ok: boolean }> {
    await delay(150);
    inbox.forEach((n) => {
      if (!ids.includes(n.id)) return;
      n.archived = archived;
      if (archived) n.read = true;
    });
    return { ok: true };
  },

  async deleteNotifications(ids: string[]): Promise<{ ok: boolean }> {
    await delay(150);
    ids.forEach((id) => deletedNotes.add(id));
    return { ok: true };
  },

  async restoreNotifications(ids: string[]): Promise<{ ok: boolean }> {
    await delay(150);
    ids.forEach((id) => deletedNotes.delete(id));
    return { ok: true };
  },

  async markNotificationsRead(ids: string[] | 'all'): Promise<{ ok: boolean }> {
    await delay(120);
    inbox.forEach((n) => {
      if (ids === 'all' ? !n.archived : ids.includes(n.id)) n.read = true;
    });
    return { ok: true };
  },

  async listPopups(_appVersion: string | null): Promise<Popup[]> {
    await delay(400);
    return popups
      .filter((p) => !closedPopups.has(p.id))
      .map((p): Popup => {
        const res = scratched.get(p.id);
        return p.scratch && res ? { ...p, scratch: { ...p.scratch, state: res.won ? 'won' : 'lost', reward: res.reward } } : p;
      });
  },

  async popupSeen(_id: string): Promise<{ ok: boolean }> {
    return { ok: true };
  },

  async closePopup(id: string): Promise<{ ok: boolean }> {
    closedPopups.add(id);
    return { ok: true };
  },

  /** Mock: always wins 20% off (the server decides with the admin's win chance). Same answer every time. */
  async scratch(id: string): Promise<ScratchResult> {
    await delay(500);
    const done = scratched.get(id);
    if (done) return done;
    const expiresAt = new Date(Date.now() + 7 * 86_400_000).toISOString();
    const res: ScratchResult = { won: true, reward: { kind: 'discount', percentOff: 20, amountOff: null, expiresAt } };
    vouchers.push({ id: `V-${id}`, label: '20% off', percentOff: 20, amountOff: null, expiresAt });
    scratched.set(id, res);
    return res;
  },

  async getRewards(): Promise<Rewards> {
    await delay(200);
    return { freeVideos, unlimitedUntil: null, vouchers: vouchers.filter((v) => !usedVouchers.has(v.id)) };
  },

  /** Same rules as the server: only the test number, only the test code. */
  async phoneLogin(input: PhoneLoginInput): Promise<PhoneLogin> {
    await delay(600);
    if (!isTestPhone(input.phone.replace(/^\+91/, ''))) throw new Error(getT().auth.phoneNotAllowed);
    if (input.otp !== MOCK_OTP) throw new Error(getT().auth.wrongCode);
    return { tokenHash: 'mock', type: 'magiclink' };
  },

  async deleteAccount(): Promise<{ ok: boolean }> {
    await delay(400);
    return { ok: true };
  },

  /** In production: verify the Play Billing purchase token on the server. */
  async verifyPayment(giftId: string): Promise<Gift> {
    await delay(900);
    const g = gifts.get(giftId);
    if (g) {
      const offer = voucherPrice(g.price);
      if (offer) usedVouchers.add(offer.rewardId);
      g.paid = true;
    }
    return mockApi.getGift(giftId);
  },

  async getBilling(): Promise<Billing> {
    await delay(200);
    return {
      credits: wallet.credits, freeVideo: wallet.freeVideo, unlimited: false, canMakeVideo: wallet.freeVideo || wallet.credits >= 50,
      plan: wallet.plan, trialAvailable: wallet.trialAvailable,
      prices: { offerId: 1, trialEnabled: true, videoCredits: 50, trialInr: 49, trialCredits: 100, trialDays: 7, monthlyInr: 299, monthlyCredits: 600 },
      history: [...wallet.history],
    };
  },

  async subscribe(_input: SubscribeInput): Promise<Checkout> {
    await delay(300);
    const trial = wallet.trialAvailable;
    return { keyId: 'mock', subscriptionId: 'sub_mock', kind: trial ? 'trial' : 'monthly', amountInr: trial ? 49 : 299, testMode: true };
  },

  async verifyCheckout(_input: VerifyCheckoutInput): Promise<Billing> {
    await delay(500);
    const trial = wallet.trialAvailable;
    wallet.trialAvailable = false;
    wallet.credits += trial ? 100 : 600;
    const end = inDays(trial ? 7 : 30);
    wallet.plan = { state: trial ? 'trial' : 'active', nextChargeAt: end, endsAt: end, canCancel: true, testMode: true, monthlyInr: 299, monthlyCredits: 600 };
    note(trial ? 'trial' : 'monthly', trial ? 100 : 600);
    return mockApi.getBilling();
  },

  async cancelPlan(): Promise<Billing> {
    await delay(400);
    if (wallet.plan) wallet.plan = { ...wallet.plan, state: 'cancelled', nextChargeAt: null, canCancel: false };
    return mockApi.getBilling();
  },

  async listLibrary(): Promise<LibraryItem[]> {
    await delay(300);
    const created: LibraryItem[] = [...gifts.values()].map((stored) => {
      const g = materialize(stored);
      return {
        id: `LIB-${g.id}`,
        kind: 'video',
        title: g.forSelf ? 'For me' : `For ${g.recipientName}`,
        subtitle: `${g.occasion[0]!.toUpperCase()}${g.occasion.slice(1)} · ${g.templateName}`,
        forSelf: Boolean(g.forSelf),
        recipientName: g.recipientName,
        occasion: g.occasion,
        templateName: g.templateName,
        status: g.status === 'paid' ? 'hd' : g.status === 'preview_ready' ? 'preview' : 'making',
        progress: g.progress,
        colors: g.colors,
        giftId: g.id,
        createdAt: g.createdAt,
      };
    });
    return [...created.reverse(), ...libraryItems];
  },
};
