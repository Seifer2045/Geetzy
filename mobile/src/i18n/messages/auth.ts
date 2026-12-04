// Strings for the sign-in screens and Google sign-in errors. `hi` must have every key of `en` (tsc checks it).
const en = {
  headline: 'Gift a Video they’ll\nnever forget',
  subtitle: 'Add their photos and name. We make a 15-second song video in Bollywood, retro or Gen Z style.',
  google: 'Continue with Google',
  phone: 'Continue with phone number',
  agreeStart: 'For users 18+. By continuing you agree to our ',
  terms: 'Terms',
  and: ' and ',
  privacy: 'Privacy Policy',
  agreeEnd: '.',
  signInFailed: 'Could not sign in',
  // phone screen
  phoneTitle: 'Your phone number',
  phoneHint: 'We’ll send a 6-digit code to verify it.',
  mobileNumber: 'Mobile number',
  codeTitle: 'Enter the code',
  codeHint: (phone: string) => `Sent to +91 ${phone}. For testing, any 6 digits work.`,
  otpLabel: 'One-time code',
  resendIn: (time: string) => `Resend code in ${time}`,
  sendCode: 'Send code',
  verify: 'Verify & continue',
  // Google sign-in errors (auth/google.ts)
  googleNeedsDevBuild: 'Google sign-in needs the development build. It does not work in Expo Go.',
  googleNoPlayServices: 'Google Play Services is missing or out of date on this phone.',
  googleNotSetUp: 'Google sign-in is not set up for this build (package name or SHA-1 does not match).',
};

const hi: typeof en = {
  headline: 'ऐसा गाना गिफ़्ट करें\nजो वो कभी न भूलें',
  subtitle: 'उनकी फ़ोटो और नाम डालें। हम बॉलीवुड, रेट्रो या Gen Z स्टाइल में 15 सेकंड का गाना वीडियो बनाते हैं।',
  google: 'Google से आगे बढ़ें',
  phone: 'फ़ोन नंबर से आगे बढ़ें',
  agreeStart: '18+ उम्र के लोगों के लिए। आगे बढ़कर आप हमारे ',
  terms: 'नियमों',
  and: ' और ',
  privacy: 'प्राइवेसी पॉलिसी',
  agreeEnd: ' से सहमत होते हैं।',
  signInFailed: 'साइन इन नहीं हो पाया',
  phoneTitle: 'आपका फ़ोन नंबर',
  phoneHint: 'इसे वेरिफ़ाई करने के लिए हम 6 अंकों का कोड भेजेंगे।',
  mobileNumber: 'मोबाइल नंबर',
  codeTitle: 'कोड डालें',
  codeHint: (phone) => `+91 ${phone} पर भेजा गया। टेस्टिंग के लिए कोई भी 6 अंक चलेंगे।`,
  otpLabel: 'वन-टाइम कोड',
  resendIn: (time) => `${time} में दोबारा कोड भेजें`,
  sendCode: 'कोड भेजें',
  verify: 'वेरिफ़ाई करें और आगे बढ़ें',
  googleNeedsDevBuild: 'Google साइन-इन के लिए डेवलपमेंट बिल्ड चाहिए। यह Expo Go में नहीं चलता।',
  googleNoPlayServices: 'इस फ़ोन में Google Play Services नहीं है या पुरानी है।',
  googleNotSetUp: 'इस बिल्ड के लिए Google साइन-इन सेट नहीं है (पैकेज नाम या SHA-1 मेल नहीं खाता)।',
};

export default { en, hi };
