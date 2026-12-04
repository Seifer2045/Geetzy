// Strings for the onboarding screen right after login (name, date of birth, app language).
// `hi` must have every key of `en` (tsc checks it).
const en = {
  /** Live headline: greets the name being typed. */
  hello: (first: string) => `Hi ${first},\nnice to meet you`,
  helloEmpty: 'Let’s make it\npersonal',
  subtitle: 'Two quick things so your songs feel personal.',
  nameLabel: 'Your name',
  namePlaceholder: 'e.g. Rahul',
  nameHint: 'Shown in the app and in songs you make for yourself.',
  dob: {
    title: 'Date of birth',
    placeholder: 'Pick your date of birth',
    missing: 'Pick your date of birth',
    what: 'your date of birth',
  },
  dobCaption: 'We’ll fill it in when you make a birthday song for yourself.',
  dobSheetNote: 'Only used for your own birthday songs.',
  missingName: 'Add your name',
  missingDob: 'Add your date of birth',
  toContinue: (what: string) => `${what} to continue`,
  languageTitle: 'App language',
  languageHint: 'Change it any time in Profile.',
  continue: 'Continue',
  start: 'Start making songs',
  notYou: 'Not you?',
  logOut: 'Log out',
  saveFailedTitle: 'Could not save',
  saveFailed: 'Check your internet and try again.',
};

const hi: typeof en = {
  hello: (first) => `नमस्ते ${first},\nआपसे मिलकर अच्छा लगा`,
  helloEmpty: 'चलिए इसे\nख़ास बनाते हैं',
  subtitle: 'बस दो बातें, ताकि आपके गाने आपके अपने लगें।',
  nameLabel: 'आपका नाम',
  namePlaceholder: 'जैसे Rahul',
  nameHint: 'अंग्रेज़ी अक्षरों में लिखें। ऐप में और आपके अपने गानों में दिखेगा।',
  dob: {
    title: 'जन्म तारीख़',
    placeholder: 'अपनी जन्म तारीख़ चुनें',
    missing: 'अपनी जन्म तारीख़ चुनें',
    what: 'आपकी जन्म तारीख़',
  },
  dobCaption: 'जब आप अपने लिए जन्मदिन का गाना बनाएँगे, तो यह अपने आप भर जाएगी।',
  dobSheetNote: 'सिर्फ़ आपके अपने जन्मदिन के गानों के लिए।',
  missingName: 'अपना नाम लिखें',
  missingDob: 'अपनी जन्म तारीख़ चुनें',
  toContinue: (what) => `आगे बढ़ने के लिए ${what}`,
  languageTitle: 'ऐप की भाषा',
  languageHint: 'इसे कभी भी प्रोफ़ाइल में बदल सकते हैं।',
  continue: 'आगे बढ़ें',
  start: 'गाने बनाना शुरू करें',
  notYou: 'आप नहीं?',
  logOut: 'लॉग आउट',
  saveFailedTitle: 'सेव नहीं हो पाया',
  saveFailed: 'अपना इंटरनेट देखें और फिर से कोशिश करें।',
};

export default { en, hi };
