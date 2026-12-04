// Strings for the Home tab. `hi` must have every key of `en` (tsc checks it).
const en = {
  /** Shown instead of a first name when nobody is signed in. */
  there: 'there',
  notifications: 'Notifications',
  notificationsUnread: (n: number) => `Notifications, ${n} unread`,
  heroLabel: 'Create a song gift',
  heroPill: 'NEW',
  heroTitle: 'Make their day\nwith a video song',
  createNow: 'Create now',
  occasions: 'Occasions',
  comingSoon: (label: string) => `${label}, coming soon`,
  soon: 'SOON',
  topTemplates: 'Top templates',
};

const hi: typeof en = {
  there: 'दोस्त',
  notifications: 'नोटिफ़िकेशन',
  notificationsUnread: (n) => `नोटिफ़िकेशन, ${n} बिना पढ़े`,
  heroLabel: 'गाने वाला गिफ़्ट बनाएँ',
  heroPill: 'नया · ₹49 में गिफ़्ट',
  heroTitle: 'एक गाने से\nउनका दिन बनाएँ',
  createNow: 'अभी बनाएँ',
  occasions: 'मौके',
  comingSoon: (label) => `${label}, जल्द आ रहा है`,
  soon: 'जल्द',
  topTemplates: 'टॉप टेम्पलेट',
};

export default { en, hi };
