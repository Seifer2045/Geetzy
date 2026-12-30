// Razorpay's SDK is only linked into builds with EXPO_PUBLIC_BILLING=razorpay (test build / website APK).
// Google Play builds leave it out completely: Play wants its own billing for digital credits (docs/RAZORPAY_SETUP.md).
const fs = require('fs');
const path = require('path');

/** Gradle runs this without Expo's .env loading, so read mobile/.env here too (a real environment variable wins). */
function billingMode() {
  if (process.env.EXPO_PUBLIC_BILLING) return process.env.EXPO_PUBLIC_BILLING.trim();
  const file = path.join(__dirname, '.env');
  if (!fs.existsSync(file)) return 'off';
  const m = /^\s*EXPO_PUBLIC_BILLING\s*=\s*["']?([a-z]+)/m.exec(fs.readFileSync(file, 'utf8'));
  return m ? m[1] : 'off';
}

module.exports = {
  dependencies: billingMode() === 'razorpay' ? {} : { 'react-native-razorpay': { platforms: { android: null, ios: null } } },
};
