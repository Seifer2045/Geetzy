// Strings for the Notifications screen (inbox, archive, rewards strip). `hi` must have every key of `en` (tsc checks it).
const en = {
  title: 'Notifications',
  markAllRead: 'Mark all read',
  inbox: 'Inbox',
  archivedTab: 'Archived',
  today: 'Today',
  earlier: 'Earlier',
  archivedHint: 'Archived notifications stay here until you delete them.',
  // undo toasts
  toastArchived: 'Archived',
  toastToInbox: 'Moved to inbox',
  toastDeleted: 'Notification deleted',
  // swipe action tiles
  archive: 'Archive',
  toInbox: 'To inbox',
  // rewards strip
  yourRewards: 'Your rewards',
  voucherNext: (label: string) => `${label} next video`,
  daysLeft: (n: number) => (n === 1 ? 'Last day' : `${n} days left`),
  freeVideos: (n: number) => (n === 1 ? '1 free HD video' : `${n} free HD videos`),
  readyToUse: 'Ready to use',
  // cards
  unread: 'Unread',
  swipeHint: 'Swipe left for more actions',
  new: 'NEW',
  open: 'Open',
  // empty states
  emptyTitle: 'No notifications yet',
  emptyBody: 'We will tell you here when your video is ready, and when there is something new for you.',
  makeVideo: 'Make a song video',
  emptyArchiveTitle: 'Nothing archived',
  emptyArchiveBody: 'Swipe left on a notification to archive it. It stays here, out of your inbox.',
  backToInbox: 'Back to inbox',
};

const hi: typeof en = {
  title: 'नोटिफ़िकेशन',
  markAllRead: 'सब पढ़ लिए',
  inbox: 'इनबॉक्स',
  archivedTab: 'आर्काइव',
  today: 'आज',
  earlier: 'पहले',
  archivedHint: 'आर्काइव किए नोटिफ़िकेशन यहीं रहेंगे, जब तक आप इन्हें हटा न दें।',
  toastArchived: 'आर्काइव हो गया',
  toastToInbox: 'इनबॉक्स में भेजा',
  toastDeleted: 'नोटिफ़िकेशन हटाया',
  archive: 'आर्काइव',
  toInbox: 'इनबॉक्स',
  yourRewards: 'आपके इनाम',
  voucherNext: (label) => `अगले वीडियो पर ${label}`,
  daysLeft: (n) => (n === 1 ? 'आख़िरी दिन' : `${n} दिन बाकी`),
  freeVideos: (n) => `${n} फ़्री HD वीडियो`,
  readyToUse: 'इस्तेमाल के लिए तैयार',
  unread: 'नहीं पढ़ा',
  swipeHint: 'और विकल्पों के लिए बाईं ओर स्वाइप करें',
  new: 'नया',
  open: 'खोलें',
  emptyTitle: 'अभी कोई नोटिफ़िकेशन नहीं',
  emptyBody: 'आपका वीडियो तैयार होने पर, या आपके लिए कुछ नया आने पर, हम यहीं बताएँगे।',
  makeVideo: 'गाना वीडियो बनाएँ',
  emptyArchiveTitle: 'कुछ भी आर्काइव नहीं',
  emptyArchiveBody: 'किसी नोटिफ़िकेशन को बाईं ओर स्वाइप करके आर्काइव करें। वह इनबॉक्स से हटकर यहाँ रहेगा।',
  backToInbox: 'इनबॉक्स पर वापस',
};

export default { en, hi };
