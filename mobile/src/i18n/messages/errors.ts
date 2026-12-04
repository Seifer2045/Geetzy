// Error / utility texts outside the screens (upload, start gift, support email, push channel, auth). `hi` must have every key of `en`.
const en = {
  signInAgain: 'Please sign in again.',
  uploadFailed: (message: string) => `Upload failed: ${message}`,
  pickTemplate: 'Pick a template first',
  couldNotStart: 'Could not start',
  /** Fallback name when the Google account has none. */
  friend: 'Friend',
  /** Android notification channel (shown in the phone's app notification settings). */
  channelDescription: (app: string) => `Your videos and offers from ${app}`,
  /** Support email. The account-detail lines under it stay English (support reads them). */
  support: {
    subject: (app: string) => `${app} support request`,
    greeting: (app: string) => `Hi ${app} team,`,
    writeProblem: 'Please write your problem here (what happened, on which screen, and attach a screenshot if you can):',
    keepDetails: 'Please keep the details below. They help us find your account.',
    noEmailApp: 'No email app found',
    emailUs: (email: string) => `Please email us at ${email}.`,
    copyEmail: 'Copy email',
  },
};

const hi: typeof en = {
  signInAgain: 'कृपया फिर से साइन इन करें।',
  uploadFailed: (message) => `अपलोड नहीं हुआ: ${message}`,
  pickTemplate: 'पहले एक टेम्पलेट चुनें',
  couldNotStart: 'शुरू नहीं हो पाया',
  friend: 'दोस्त',
  channelDescription: (app) => `${app} से आपके वीडियो और ऑफ़र`,
  support: {
    subject: (app) => `${app} सपोर्ट रिक्वेस्ट`,
    greeting: (app) => `नमस्ते ${app} टीम,`,
    writeProblem: 'अपनी परेशानी यहाँ लिखें (क्या हुआ, किस स्क्रीन पर, और हो सके तो एक स्क्रीनशॉट भी जोड़ें):',
    keepDetails: 'नीचे की जानकारी रहने दें। इससे हमें आपका अकाउंट ढूँढने में मदद मिलती है।',
    noEmailApp: 'कोई ईमेल ऐप नहीं मिला',
    emailUs: (email) => `कृपया हमें ${email} पर ईमेल करें।`,
    copyEmail: 'ईमेल कॉपी करें',
  },
};

export default { en, hi };
