import { Linking, Platform } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import type { User } from '@/api/types';
import { showAlert } from '@/components/AppAlert';
import { brand } from '@/config/brand';
import { getT } from '@/i18n';

export const SUPPORT_EMAIL = brand.supportEmail;

/** mailto: link with a ready-made support email. The account details help us find the user. */
export const buildSupportMailto = (user?: User | null): string => {
  const t = getT().errors.support;
  const subject = t.subject(brand.name);
  const body = [
    t.greeting(brand.name),
    '',
    t.writeProblem,
    '',
    '',
    '',
    '',
    '----',
    t.keepDetails,
    // These labels stay English: support reads them.
    `Name: ${user?.name || '-'}`,
    `Email: ${user?.email || '-'}`,
    `Phone: ${user?.phone || '-'}`,
    `User ID: ${user?.id || '-'}`,
    `App version: ${brand.version}`,
    `Device: ${Platform.OS === 'android' ? 'Android' : Platform.OS} ${String(Platform.Version)}`,
  ].join('\n');
  return `mailto:${SUPPORT_EMAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
};

/** Opens the user's email app. Falls back to an alert with the address (and a copy button). */
export const openSupport = async (user?: User | null) => {
  try {
    // No canOpenURL: on Android 11+ it needs extra <queries> in the manifest, openURL does not.
    await Linking.openURL(buildSupportMailto(user));
  } catch {
    const t = getT();
    showAlert(
      t.errors.support.noEmailApp,
      t.errors.support.emailUs(SUPPORT_EMAIL),
      [
        { text: t.errors.support.copyEmail, onPress: () => void Clipboard.setStringAsync(SUPPORT_EMAIL) },
        { text: t.common.ok, style: 'cancel' },
      ],
      { tone: 'warning' },
    );
  }
};
