// Strings for the "making" screen (video being made). `hi` must have every key of `en` (tsc checks it).
const en = {
  steps: {
    ready: 'Getting everything ready',
    song: 'Adding your song',
    sync: 'Syncing photos to the beat',
    final: 'Final touches',
  },
  stepDone: 'Done',
  stepNow: 'In progress',
  almostDone: 'Almost done',
  minutesLeft: (n: number) => `About ${n} min left`,
  secondsLeft: (n: number) => `About ${n} seconds left`,
  percent: (n: number) => `${n} percent`,
  titleSelf: 'Making your video',
  titleFor: (name: string) => `Making ${name}’s video`,
  titleThem: 'Making their video',
  failTitle: 'We couldn’t make the video',
  failBody: 'Something went wrong while making it. You were not charged. Please try again.',
  goToLibrary: 'Go to Library',
  footer: 'You can close the app. We’ll send you a notification when it’s ready.',
  notifyMe: 'Notify me when it’s ready',
};

const hi: typeof en = {
  steps: {
    ready: 'सब कुछ तैयार हो रहा है',
    song: 'आपका गाना जुड़ रहा है',
    sync: 'फ़ोटो बीट पर सेट हो रहे हैं',
    final: 'आख़िरी टच',
  },
  stepDone: 'हो गया',
  stepNow: 'चल रहा है',
  almostDone: 'बस हो ही गया',
  minutesLeft: (n) => `लगभग ${n} मिनट बाकी`,
  secondsLeft: (n) => `लगभग ${n} सेकंड बाकी`,
  percent: (n) => `${n} प्रतिशत`,
  titleSelf: 'आपका वीडियो बन रहा है',
  titleFor: (name) => `${name} का वीडियो बन रहा है`,
  titleThem: 'उनका वीडियो बन रहा है',
  failTitle: 'वीडियो नहीं बन पाया',
  failBody: 'वीडियो बनाते समय कुछ गड़बड़ हो गई। आपसे कोई पैसे नहीं कटे। कृपया फिर से कोशिश करें।',
  goToLibrary: 'लाइब्रेरी में जाएँ',
  footer: 'आप ऐप बंद कर सकते हैं। वीडियो तैयार होते ही हम आपको नोटिफ़िकेशन भेज देंगे।',
  notifyMe: 'तैयार होने पर बताएँ',
};

export default { en, hi };
