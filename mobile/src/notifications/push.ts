import { Linking, Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';
import { router, type Href } from 'expo-router';
import { api } from '@/api/client';
import { brand } from '@/config/brand';
import { env } from '@/config/env';
import { getT } from '@/i18n';

/**
 * Push notifications (Firebase Cloud Messaging through expo-notifications).
 *
 * - The phone's FCM token goes to the backend (POST /devices); the backend sends pushes with FCM HTTP v1.
 * - A tap opens the notification's `data.route` (e.g. /create/preview?giftId=…). On a cold start the route waits until
 *   the tabs are on screen (`takePendingRoute`).
 * - expo-notifications / expo-application are native modules: they are loaded lazily, so Expo Go or a dev build made
 *   before they were added keeps working (pushes are then simply off).
 * - Without mobile/google-services.json the token call fails: pushes stay off, the in-app inbox still works.
 */

type Notifications = typeof import('expo-notifications');
let notifModule: Notifications | null | undefined;
const N = (): Notifications | null => {
  if (notifModule !== undefined) return notifModule;
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    notifModule = require('expo-notifications') as Notifications;
  } catch {
    notifModule = null;
  }
  return notifModule;
};

export const CHANNEL_ID = 'geetzy';
const TOKEN_KEY = 'push.token';
/** When the saved token was last sent: the same token is sent again at most twice a day (keeps "last seen" fresh). */
const SENT_AT_KEY = 'push.sentAt';
const RESEND_MS = 12 * 60 * 60_000;

/** The installed app's version ("1.3.0"), for version-targeted messages and update pop-ups. */
export const appVersion = (): string | null => {
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const app = require('expo-application') as typeof import('expo-application');
    if (app.nativeApplicationVersion) return app.nativeApplicationVersion;
  } catch {
    // older build without expo-application
  }
  return Constants.expoConfig?.version ?? null;
};

export type PushPermission = 'granted' | 'denied' | 'undetermined' | 'unavailable';

export const pushPermission = async (): Promise<PushPermission> => {
  const n = N();
  if (!n) return 'unavailable';
  try {
    const { status } = await n.getPermissionsAsync();
    return status === 'granted' ? 'granted' : status === 'denied' ? 'denied' : 'undetermined';
  } catch {
    return 'unavailable';
  }
};

/** Shows the system "Allow notifications?" dialog (Android 13+ / iOS). True = allowed. */
export const requestPushPermission = async (): Promise<boolean> => {
  const n = N();
  if (!n) return false;
  try {
    await ensureChannel(n); // Android 13 shows the dialog only once a channel exists
    const { status } = await n.requestPermissionsAsync();
    return status === 'granted';
  } catch {
    return false;
  }
};

export const openSystemSettings = () => void Linking.openSettings();

const ensureChannel = async (n: Notifications) => {
  if (Platform.OS !== 'android') return;
  await n.setNotificationChannelAsync(CHANNEL_ID, {
    name: brand.name,
    description: getT().errors.channelDescription(brand.name),
    importance: n.AndroidImportance.HIGH,
    vibrationPattern: [0, 180, 120, 180],
    lightColor: '#FF4D8D',
    showBadge: true,
  });
};

/**
 * Sends this phone's token to the backend (when allowed). Safe to call often: calls at the same time share one request,
 * and a token the server already has is not sent again for 12 hours. False = pushes are off on this phone.
 *
 * Note: expo-notifications fires the push-token listener every time getDevicePushTokenAsync() runs. That listener
 * calls this function, so without the two guards above it looped forever (hundreds of POST /devices a second).
 * `known` = the token the listener already received, so it is not asked for again.
 */
let inFlight: Promise<boolean> | null = null;

export const registerDevice = (known?: string): Promise<boolean> => {
  inFlight ??= sendToken(known).finally(() => {
    inFlight = null;
  });
  return inFlight;
};

const sendToken = async (known?: string): Promise<boolean> => {
  const n = N();
  if (!n || env.useMock) return false;
  try {
    if ((await pushPermission()) !== 'granted') return false;
    await ensureChannel(n);
    let token = known ?? '';
    if (!token) {
      const { data } = await n.getDevicePushTokenAsync();
      token = typeof data === 'string' ? data : '';
    }
    if (!token) return false;
    const [saved, sentAt] = await Promise.all([AsyncStorage.getItem(TOKEN_KEY), AsyncStorage.getItem(SENT_AT_KEY)]);
    if (saved === token && Date.now() - Number(sentAt ?? 0) < RESEND_MS) return true;
    await api.registerDevice({ token, platform: Platform.OS === 'ios' ? 'ios' : 'android', appVersion: appVersion() });
    await AsyncStorage.multiSet([
      [TOKEN_KEY, token],
      [SENT_AT_KEY, String(Date.now())],
    ]);
    return true;
  } catch (e) {
    if (__DEV__) console.warn('[push] not registered:', e instanceof Error ? e.message : e);
    return false;
  }
};

/** Sign-out: this phone stops getting the user's pushes. Never throws. */
export const unregisterDevice = async () => {
  try {
    const token = await AsyncStorage.getItem(TOKEN_KEY);
    await AsyncStorage.multiRemove([TOKEN_KEY, SENT_AT_KEY]);
    if (token && !env.useMock) await api.unregisterDevice(token);
  } catch {
    // signed out anyway
  }
};

// ───────────────────────────────────────────── taps
let pendingRoute: string | null = null;
let tabsReady = false;
let lastHandled: string | null = null;

const safeRoute = (route: unknown): string | null =>
  typeof route === 'string' && route.startsWith('/') && !route.startsWith('//') ? route : null;

const openRoute = (route: string) => {
  if (!tabsReady) {
    pendingRoute = route;
    return;
  }
  if (route === '/') router.navigate('/');
  else router.push(route as Href);
};

/** The tabs layout calls this once it is on screen: opens a notification tapped while the app was closed. */
export const takePendingRoute = () => {
  tabsReady = true;
  const r = pendingRoute;
  pendingRoute = null;
  if (r) setTimeout(() => openRoute(r), 50);
};

type ResponseLike = { notification: { request: { identifier: string; content: { data?: Record<string, unknown> | null } } } };

const handleResponse = (res: ResponseLike | null, onOpen?: () => void) => {
  if (!res || res.notification.request.identifier === lastHandled) return;
  lastHandled = res.notification.request.identifier;
  onOpen?.();
  const route = safeRoute(res.notification.request.content.data?.route);
  if (route) openRoute(route);
};

/**
 * Call once at app start. Shows pushes as a banner while the app is open, opens the right screen on a tap, and re-sends
 * the token when FCM rotates it. `onActivity` runs when a push arrives or is tapped (refresh the inbox).
 */
export const setupNotifications = (onActivity: () => void): (() => void) => {
  const n = N();
  if (!n) return () => undefined;
  try {
    n.setNotificationHandler({
      handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: false }),
    });
    void ensureChannel(n);
    const received = n.addNotificationReceivedListener(() => onActivity());
    const tapped = n.addNotificationResponseReceivedListener((res) => handleResponse(res, onActivity));
    // A NEW token from FCM (it rotates now and then). The same token again is ignored by registerDevice.
    const rotated = n.addPushTokenListener((t) => void registerDevice(typeof t.data === 'string' ? t.data : undefined));
    void n.getLastNotificationResponseAsync().then((res) => handleResponse(res, onActivity)).catch(() => undefined);
    return () => {
      received.remove();
      tapped.remove();
      rotated.remove();
    };
  } catch {
    return () => undefined;
  }
};
