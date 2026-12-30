import { useSettings, type AppLanguage } from '@/store/settings';
import auth from './messages/auth';
import billing from './messages/billing';
import catalog from './messages/catalog';
import common from './messages/common';
import components from './messages/components';
import create from './messages/create';
import details from './messages/details';
import errors from './messages/errors';
import explore from './messages/explore';
import format from './messages/format';
import home from './messages/home';
import legal from './messages/legal';
import library from './messages/library';
import making from './messages/making';
import notifications from './messages/notifications';
import onboarding from './messages/onboarding';
import popups from './messages/popups';
import preview from './messages/preview';
import profile from './messages/profile';
import song from './messages/song';
import trim from './messages/trim';

export type { AppLanguage } from '@/store/settings';

/**
 * All app text, one dictionary per language. Each area file has `en` + `hi` (typed `typeof en`, so tsc fails when a
 * Hindi line is missing). Text with a value in it is a small function: `t.common.stepOf(1, 4)`.
 */
const build = (l: AppLanguage) => ({
  auth: auth[l],
  billing: billing[l],
  catalog: catalog[l],
  common: common[l],
  components: components[l],
  create: create[l],
  details: details[l],
  errors: errors[l],
  explore: explore[l],
  format: format[l],
  home: home[l],
  legal: legal[l],
  library: library[l],
  making: making[l],
  notifications: notifications[l],
  onboarding: onboarding[l],
  popups: popups[l],
  preview: preview[l],
  profile: profile[l],
  song: song[l],
  trim: trim[l],
});

export type Messages = ReturnType<typeof build>;

const messages: Record<AppLanguage, Messages> = { en: build('en'), hi: build('hi') };

/** The current app language; components using it re-render when it changes. */
export const useAppLanguage = () => useSettings((s) => s.appLanguage);

/** The text of the current app language, inside a component: `const t = useT(); t.home.createNow`. */
export const useT = (): Messages => messages[useAppLanguage()];

/** Outside React (alerts from utils, share errors, formatters): the text of the language chosen right now. */
export const getT = (): Messages => messages[useSettings.getState().appLanguage];

export const getAppLanguage = (): AppLanguage => useSettings.getState().appLanguage;
