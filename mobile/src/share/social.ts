import { useCallback, useEffect, useState } from 'react';
import { AppState, Linking, Platform, Share as TextShare } from 'react-native';
import { File, Paths } from 'expo-file-system';
import { brand } from '@/config/brand';
import { env } from '@/config/env';
import { getT } from '@/i18n';

/**
 * Sharing the finished gift video straight into Instagram / WhatsApp.
 *
 * - Finds out which of the two apps are on the phone (Android: package check, iOS: URL schemes),
 *   so the screen only offers what will work.
 * - Downloads the HD video once into the cache and hands the FILE to the other app (not a link).
 * - Instagram Story opens the Story editor directly when EXPO_PUBLIC_FACEBOOK_APP_ID is set
 *   (Meta needs an app id for that); without one it opens Instagram's own share screen, which also has "Story".
 * - WhatsApp has no "post to Status" API: the video opens WhatsApp's chat picker, where "My status" is the first row.
 *
 * react-native-share is a native module: it is loaded lazily so Expo Go / an old dev build without it
 * keeps working (everything then falls back to the plain text share sheet).
 */

type RNShareModule = typeof import('react-native-share').default;
let shareModule: RNShareModule | null | undefined;
const nativeShare = (): RNShareModule | null => {
  if (shareModule !== undefined) return shareModule;
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    shareModule = (require('react-native-share') as { default: RNShareModule }).default;
  } catch {
    shareModule = null;
  }
  return shareModule;
};

export type ShareTarget = 'igStory' | 'waStatus' | 'whatsapp' | 'instagram' | 'save' | 'more';

export type SocialApps = {
  instagram: boolean;
  whatsapp: boolean;
  /** Only WhatsApp Business is installed (send there instead). */
  whatsappBusinessOnly: boolean;
  /** False until the first check has finished (hide app-specific buttons until then, no flicker). */
  checked: boolean;
};

const PKG = { instagram: 'com.instagram.android', whatsapp: 'com.whatsapp', whatsappBusiness: 'com.whatsapp.w4b' } as const;

const androidInstalled = async (pkg: string) => {
  const mod = nativeShare();
  if (!mod) return false;
  try {
    return (await mod.isPackageInstalled(pkg)).isInstalled;
  } catch {
    return false;
  }
};

const iosInstalled = async (scheme: string) => {
  try {
    return await Linking.canOpenURL(scheme);
  } catch {
    return false;
  }
};

const detectApps = async (): Promise<SocialApps> => {
  if (Platform.OS === 'android') {
    const [instagram, whatsapp, business] = await Promise.all([
      androidInstalled(PKG.instagram),
      androidInstalled(PKG.whatsapp),
      androidInstalled(PKG.whatsappBusiness),
    ]);
    return { instagram, whatsapp: whatsapp || business, whatsappBusinessOnly: business && !whatsapp, checked: true };
  }
  if (Platform.OS === 'ios') {
    const [instagram, whatsapp] = await Promise.all([iosInstalled('instagram://'), iosInstalled('whatsapp://')]);
    return { instagram, whatsapp, whatsappBusinessOnly: false, checked: true };
  }
  return { instagram: false, whatsapp: false, whatsappBusinessOnly: false, checked: true };
};

/** Which share apps are on this phone. Checked again when the app comes back to the front (they may have just installed one). */
export const useSocialApps = (): SocialApps => {
  const [apps, setApps] = useState<SocialApps>({ instagram: false, whatsapp: false, whatsappBusinessOnly: false, checked: false });
  const refresh = useCallback(() => {
    void detectApps().then(setApps);
  }, []);
  useEffect(() => {
    refresh();
    const sub = AppState.addEventListener('change', (s) => s === 'active' && refresh());
    return () => sub.remove();
  }, [refresh]);
  return apps;
};

// ---------------------------------------------------------------------------------------------------------------

const downloads = new Map<string, Promise<string>>();

/** Local file:// path of the video, downloaded once per gift (taps on several buttons share one download). */
export const localVideo = (giftId: string, url: string): Promise<string> => {
  const key = `${giftId}|${url}`;
  const existing = downloads.get(key);
  if (existing) return existing;
  const job = (async () => {
    const file = new File(Paths.cache, `geetzy-${giftId.replace(/[^\w-]/g, '')}.mp4`);
    if (file.exists && file.size > 0) return file.uri;
    const done = await File.downloadFileAsync(url, file, { idempotent: true });
    return done.uri;
  })();
  downloads.set(key, job);
  job.catch(() => downloads.delete(key)); // a failed download can be tried again
  return job;
};

/** Start the download early (when the share panel shows) so the first tap is instant. */
export const prefetchVideo = (giftId: string, url: string | null | undefined) => {
  if (url?.startsWith('http')) localVideo(giftId, url).catch(() => undefined);
};

const cancelled = (e: unknown) => {
  const msg = String((e as { message?: string })?.message ?? e).toLowerCase();
  return msg.includes('did not share') || msg.includes('cancel') || msg.includes('dismiss');
};

export class ShareError extends Error {
  constructor(
    public readonly title: string,
    message: string,
  ) {
    super(message);
  }
}

const saveToGallery = async (path: string) => {
  // Imported lazily for the same reason as react-native-share (native module).
  const MediaLibrary = await import('expo-media-library');
  const perm = await MediaLibrary.requestPermissionsAsync(true, ['video']);
  if (!perm.granted) {
    const t = getT().preview.errors;
    throw new ShareError(t.galleryTitle, t.galleryBody(brand.name));
  }
  await MediaLibrary.Asset.create(path);
};

type ShareInput = {
  target: ShareTarget;
  giftId: string;
  /** HD video URL from the server. mock:// (or empty) = text only. */
  videoUrl: string | null | undefined;
  /** Caption for chat shares / the share sheet. */
  message: string;
  apps: SocialApps;
};

/** Returns 'saved' when the video went to the gallery (the screen shows a toast), otherwise 'shared'. Throws ShareError. */
export const shareVideo = async ({ target, giftId, videoUrl, message, apps }: ShareInput): Promise<'shared' | 'saved' | 'cancelled'> => {
  const mod = nativeShare();
  const real = Boolean(videoUrl?.startsWith('http'));
  const t = getT().preview.errors;

  if (!real || !mod) {
    if (target === 'save') {
      throw new ShareError(t.notAvailableTitle, real ? t.needsNewBuild : t.notReady);
    }
    await TextShare.share({ message });
    return 'shared';
  }

  let path: string;
  try {
    path = await localVideo(giftId, videoUrl as string);
  } catch {
    throw new ShareError(t.getVideoTitle, t.getVideoBody);
  }

  const whatsapp = apps.whatsappBusinessOnly ? mod.Social.WHATSAPPBUSINESS : mod.Social.WHATSAPP;
  const video = { url: path, type: 'video/mp4', filename: `geetzy-${giftId}` };

  try {
    switch (target) {
      case 'igStory':
        if (env.facebookAppId) {
          await mod.shareSingle({
            social: mod.Social.INSTAGRAM_STORIES as never,
            appId: env.facebookAppId,
            backgroundVideo: path,
          });
        } else {
          await mod.shareSingle({ ...video, social: mod.Social.INSTAGRAM as never });
        }
        return 'shared';
      case 'instagram':
        await mod.shareSingle({ ...video, social: mod.Social.INSTAGRAM as never });
        return 'shared';
      case 'waStatus':
        // No caption: it would be stuck onto the status. WhatsApp opens its picker with "My status" on top.
        await mod.shareSingle({ ...video, social: whatsapp as never });
        return 'shared';
      case 'whatsapp':
        await mod.shareSingle({ ...video, message, social: whatsapp as never });
        return 'shared';
      case 'save':
        await saveToGallery(path);
        return 'saved';
      case 'more':
        await mod.open({ ...video, message, failOnCancel: false });
        return 'shared';
    }
  } catch (e) {
    if (e instanceof ShareError) throw e;
    if (cancelled(e)) return 'cancelled';
    throw new ShareError(t.shareTitle, t.shareBody);
  }
};
