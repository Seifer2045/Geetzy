import type { AppLanguage } from '@/store/settings';
// API contract — keep in sync with backend/app/schemas.py

export type Occasion = 'birthday' | 'anniversary' | 'apology' | 'festival';
export type TemplateStyle = 'bollywood' | 'retro' | 'genz';
export type Mood = 'happy' | 'filmy' | 'romantic' | 'party';
export type Singer = 'female' | 'male' | 'duet';

export type Template = {
  id: string;
  name: string;
  occasion: Occasion;
  style: TemplateStyle;
  /** Price in INR, decided by the server (dynamic). */
  price: number;
  /** Shown struck-through when present. */
  originalPrice: number | null;
  currency: 'INR';
  durationSec: number;
  photosMin: number;
  photosMax: number;
  /** Sent by the server (admin stats); not shown in the app. */
  madeCount: number;
  description: string;
  tags: string[];
  /** Thumbnail gradient until real preview images exist. */
  colors: readonly [string, string];
  previewUrl: string | null;
  trending: boolean;
  // Managed from the admin dashboard. Older servers omit these, so they are optional.
  categoryId?: string | null;
  /** Category slug (same as the old occasion for the built-in ones). */
  category?: string | null;
  orientation?: Orientation;
  songMode?: SongMode;
  /** songMode 'fixed' only: the template's shared song, played on the song screen. */
  songUrl?: string | null;
  /** songMode 'fixed' only: the video uses the shared song from this second of the file. */
  songStartSec?: number;
  /** songMode 'fixed' only: a voice says the name over the shared song. False = it plays as it is (e.g. original audio). */
  songSpeaksName?: boolean;
  thumbUrl?: string | null;
  /** The video shows a date: the user picks day + month on the details screen (any occasion, despite the name). */
  needsBirthday?: boolean;
  /** What that date is, for the wording ("Their birthday", "Your anniversary date", "The special date"). */
  dateKind?: DateKind | null;
  /** The video also shows the year: the user picks it too. */
  needsYear?: boolean;
  /** Only from GET /home: the badge the admin gave this template on the Home list (Trending, New, …). */
  tag?: TemplateTag | null;
};

/** Same tones as the Badge component. */
export type TagTone = 'brand' | 'gold' | 'pink' | 'success' | 'light' | 'dark';
export type TemplateTag = { name: string; tone: TagTone; emoji?: string };

export type DateKind = 'birthday' | 'anniversary' | 'special';

export type Orientation = 'vertical' | 'horizontal';
/**
 * How the template's music works.
 * ai = the user makes a personal AI song · fixed = the template's own song (the user may upload their own instead)
 * upload = the user's own song · none = no song step at all.
 */
export type SongMode = 'ai' | 'fixed' | 'upload' | 'none';

export type Category = {
  id: string;
  slug: string;
  name: string;
  emoji: string | null;
  colors: readonly [string, string];
};

export type TemplateQuery = {
  occasion?: Occasion;
  /** Category slug (admin-managed). */
  category?: string;
  style?: TemplateStyle;
  q?: string;
};

export type Language = 'hindi' | 'hinglish' | 'english' | 'punjabi' | 'tamil' | 'telugu';
export type MusicStyle = 'bollywood_pop' | 'punjabi_bhangra' | 'acoustic' | 'lofi' | 'edm_party' | 'sufi' | 'ballad';
export type Relationship = 'friend' | 'partner' | 'mom' | 'dad' | 'sibling' | 'colleague' | 'relative';
export type Trait = 'funny' | 'caring' | 'foodie' | 'always_late' | 'dancer' | 'traveller' | 'gamer' | 'bookworm' | 'sporty' | 'shy';

/** What makes the AI song personal (the server turns this into the ElevenLabs prompt). */
export type SongPrefs = {
  language: Language;
  musicStyle: MusicStyle | null;
  relationship: Relationship | null;
  /** Up to 3. */
  traits: Trait[];
  /** Free text, max 150 characters. */
  idea: string;
};

/** The song the user makes on the song screen BEFORE the gift exists (one per create flow). */
export type SongDraftInput = {
  draftId: string;
  templateId: string;
  recipientName: string;
  /** '' when forSelf. */
  senderName: string;
  funFact: string;
  /** "For me": the video is about the user themselves (no sender, no relationship). */
  forSelf?: boolean;
  mood: Mood;
  singer: Singer;
  prefs: SongPrefs;
};
export type SongDraft = { audioUrl: string; durationSec: number; triesUsed: number; triesLeft: number };

export type SongSource =
  | { type: 'ai'; mood: Mood; singer: Singer; version: number; lyrics: string; draftId?: string; prefs: SongPrefs }
  | {
      type: 'upload';
      fileName: string;
      /** Path in the Supabase `gift-uploads` bucket: `{userId}/...` */
      storagePath: string;
      durationSec: number;
      trimStartSec: number;
      fade: boolean;
    };

export type CreateGiftInput = {
  templateId: string;
  recipientName: string;
  /** '' when forSelf. */
  senderName: string;
  funFact: string;
  /** "For me": the video is about the user themselves. */
  forSelf?: boolean;
  /** For me only: remember the date in the profile for next time. */
  saveMyDate?: boolean;
  /** The user's date. Only for templates with needsBirthday, otherwise null; the year only with needsYear. */
  birthDay?: number | null;
  birthMonth?: number | null;
  birthYear?: number | null;
  /** Paths in the Supabase `gift-uploads` bucket (uploaded by the app first). */
  photoPaths: string[];
  /** null when the template has no song (song mode 'none'). */
  song: SongSource | null;
  /** One id per create flow: sending the same request again returns the same gift and never charges twice. */
  requestId?: string;
};

// ───────────────────────────────────────────── credits + plan (backend services/billing.py)
export type Billing = {
  credits: number;
  freeVideo: boolean;
  unlimited: boolean;
  canMakeVideo: boolean;
  plan: {
    state: 'trial' | 'active' | 'payment_failed' | 'cancelled';
    /** The next automatic payment; null once cancelled. */
    nextChargeAt: string | null;
    endsAt: string | null;
    canCancel: boolean;
    testMode: boolean;
    /** What THIS user pays and gets each month (kept when the price changes for new users). */
    monthlyInr: number;
    monthlyCredits: number;
  } | null;
  trialAvailable: boolean;
  /** Today's offer (admin → Plans & pricing). */
  prices: {
    /** Sent back when subscribing: the server refuses if the price has changed since. */
    offerId: number;
    trialEnabled: boolean;
    videoCredits: number;
    trialInr: number;
    trialCredits: number;
    trialDays: number;
    monthlyInr: number;
    monthlyCredits: number;
    texts?: Partial<Record<AppLanguage, OfferTexts>>;
  };
  history: CreditEntry[];
};

type PlanTexts = { badge: string; title: string; subtitle: string };
/** Paywall words from the admin; may hold {credits} {videos} {days} {price} {cost} (billing/texts.ts fills them). */
export type OfferTexts = { trial: PlanTexts; monthly: PlanTexts; benefits: string[] };

export type CreditEntry = {
  id: string;
  kind: 'trial' | 'monthly' | 'admin' | 'scratch' | 'video' | 'free_video' | 'returned' | 'expired' | 'cleared';
  delta: number;
  createdAt: string;
};

export type Checkout = { keyId: string; subscriptionId: string; kind: 'trial' | 'monthly'; amountInr: number; testMode: boolean };
export type SubscribeInput = { offerId: number };
export type VerifyCheckoutInput = { paymentId: string; subscriptionId: string; signature: string };

export type GiftStatus =
  | 'queued'
  | 'writing_lyrics'
  | 'composing'
  | 'rendering'
  | 'preview_ready'
  | 'paid'
  | 'failed';

export type Gift = {
  id: string;
  templateId: string;
  occasion: Occasion;
  recipientName: string;
  senderName: string;
  forSelf?: boolean;
  status: GiftStatus;
  /** 0..1 */
  progress: number;
  createdAt: string;
  previewUrl: string | null;
  hdUrl: string | null;
  colors: readonly [string, string];
  templateName: string;
  price: number;
  /** A scratch-card voucher that lowers this video's price (only while it waits for payment). */
  offer?: Offer | null;
};

/** Voucher price: Play charges fixed tiers, so a discount drops to the highest tier at or below it. 0 = free. */
export type Offer = { price: number; originalPrice: number; label: string; rewardId: string; expiresAt: string };

export type LibraryKind = 'video' | 'draft';

export type LibraryItem = {
  id: string;
  kind: LibraryKind;
  title: string;
  subtitle: string;
  status: 'hd' | 'preview' | 'making' | 'failed' | 'draft';
  progress: number;
  colors: readonly [string, string];
  giftId: string | null;
  createdAt: string;
  /** Card picture: a frame of the gift's video, or the template's picture. */
  thumbUrl?: string | null;
  /** Watchable file (HD once paid, else the watermarked preview); null while making. Signed, valid ~1 h. */
  previewUrl?: string | null;
  /**
   * The parts of the title/subtitle, so the app writes them in its own language (`utils/libraryText.ts`).
   * `title`/`subtitle` above are the English text (older servers send only those).
   */
  forSelf?: boolean;
  recipientName?: string | null;
  occasion?: Occasion | null;
  templateName?: string | null;
};

/** The user's own saved date (birthday, anniversary, special day), for "For me" videos. */
export type MyDate = { day: number; month: number; year: number | null };
/** GET /me: the user's name and saved dates, to fill a "For me" video. */
export type Me = {
  name: string;
  myDates: Partial<Record<DateKind, MyDate>>;
  pushEnabled?: boolean;
  /** Language of the app screens, saved on the profile so pushes and server texts match ('en' | 'hi'). */
  appLanguage?: AppLanguage;
  /** false = show the onboarding screen (name, date of birth, language). Missing (older server) = treat as done. */
  onboarded?: boolean;
  /** Date of birth from onboarding, 'YYYY-MM-DD'. */
  birthDate?: string | null;
};
/** POST /auth/phone: only the test number works (no SMS provider yet). */
export type PhoneLoginInput = { phone: string; otp: string };
/** One-time Supabase token → `supabase.auth.verifyOtp({ token_hash: tokenHash, type })` = a real session. */
export type PhoneLogin = { tokenHash: string; type: 'magiclink' };
/** POST /me/onboarding */
export type OnboardingInput = { name: string; birthDate: string; appLanguage: AppLanguage };
/** PATCH /me */
export type UpdateMeInput = { pushEnabled?: boolean; appLanguage?: AppLanguage };

// ───────────────────────────────────────────── notifications (backend/app/api/notifications.py)
export type NotificationKind = 'admin' | 'video_ready' | 'video_failed';

export type AppNotification = {
  id: string;
  kind: NotificationKind;
  title: string;
  body: string;
  /** Admin's picture: the card background. */
  imageUrl: string | null;
  /** App path to open on tap, e.g. /library or /create/preview?giftId=… */
  route: string | null;
  giftId: string | null;
  read: boolean;
  /** In the Archived tab (swiped away from the inbox). Missing on an old server = false. */
  archived?: boolean;
  createdAt: string;
};

/** The two lists on the Notifications screen. */
export type NotificationBox = 'inbox' | 'archived';

/** unreadCount = unread INBOX items (the bell badge). archivedCount = size of the Archived tab. */
export type NotificationsPage = { items: AppNotification[]; unreadCount: number; archivedCount?: number };

export type Reward =
  | { kind: 'credit'; credits: number }
  | { kind: 'discount'; percentOff: number | null; amountOff: number | null; expiresAt: string };

export type ScratchInfo = { state: 'new' | 'won' | 'lost'; reward: Reward | null; prizeHint: string };

export type PopupType = 'scratch' | 'update' | 'info';

export type Popup = {
  id: string;
  type: PopupType;
  title: string;
  body: string;
  imageUrl: string | null;
  ctaLabel: string | null;
  ctaRoute: string | null;
  endsAt: string | null;
  /** Update pop-up that blocks the app (no close button). */
  force: boolean;
  storeUrl: string | null;
  minVersion: string | null;
  scratch: ScratchInfo | null;
};

export type ScratchResult = { won: boolean; reward: Reward | null };

export type Voucher = { id: string; label: string; percentOff: number | null; amountOff: number | null; expiresAt: string };

export type Rewards = { freeVideos: number; unlimitedUntil: string | null; vouchers: Voucher[] };

export type DeviceInput = { token: string; platform: 'android' | 'ios'; appVersion: string | null };

export type User = {
  id: string;
  name: string;
  email: string;
  phone: string | null;
};
