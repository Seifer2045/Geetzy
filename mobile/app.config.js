// Adds Firebase (push notifications) when google-services.json is available, so a build without it still works:
//  - on EAS: the file environment variable GOOGLE_SERVICES_JSON (the file is git-ignored, so it is not uploaded);
//  - locally: mobile/google-services.json (from the Firebase console, docs/PUSH_SETUP.md).
// A store build (EAS profile "production") stops here when it would ship in mock mode or without the login keys:
// those come from EAS environment variables, and a missing one would silently give reviewers a fake app.
const fs = require('fs');
const path = require('path');

const STORE_PROFILES = ['production'];
const REQUIRED = [
  'EXPO_PUBLIC_API_URL',
  'EXPO_PUBLIC_SUPABASE_URL',
  'EXPO_PUBLIC_SUPABASE_ANON_KEY',
  'EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID',
];

function googleServicesFile() {
  const fromEas = process.env.GOOGLE_SERVICES_JSON;
  if (fromEas && fs.existsSync(fromEas)) return fromEas;
  return fs.existsSync(path.join(__dirname, 'google-services.json')) ? './google-services.json' : undefined;
}

function checkStoreBuild() {
  const profile = process.env.EAS_BUILD_PROFILE;
  if (!STORE_PROFILES.includes(profile)) return;
  const problems = REQUIRED.filter((k) => !process.env[k]);
  if (process.env.EXPO_PUBLIC_USE_MOCK !== 'false') problems.push('EXPO_PUBLIC_USE_MOCK must be "false"');
  // Google Play asks for its own billing for digital credits: a Razorpay build must never reach the Play Console.
  if ((process.env.EXPO_PUBLIC_BILLING || 'off') !== 'off') problems.push('EXPO_PUBLIC_BILLING must be off for Google Play');
  if ((process.env.EXPO_PUBLIC_API_URL || '').startsWith('http://')) problems.push('EXPO_PUBLIC_API_URL must be https');
  if (!googleServicesFile()) problems.push('GOOGLE_SERVICES_JSON (push notifications)');
  if (problems.length) {
    throw new Error(`Store build "${profile}" is missing settings: ${problems.join(', ')}. ` +
      'Add them in EAS (expo.dev → project → Environment variables → production).');
  }
}

module.exports = ({ config }) => {
  checkStoreBuild();
  const firebase = googleServicesFile();
  return {
    ...config,
    android: { ...config.android, ...(firebase ? { googleServicesFile: firebase } : {}) },
  };
};
