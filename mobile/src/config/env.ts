const supabaseUrl = process.env.EXPO_PUBLIC_SUPABASE_URL ?? '';
const supabaseAnonKey = process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY ?? '';
const googleWebClientId = process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '';
const facebookAppId = process.env.EXPO_PUBLIC_FACEBOOK_APP_ID ?? '';

export const env = {
  useMock: process.env.EXPO_PUBLIC_USE_MOCK !== 'false',
  apiUrl: process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000',
  /** Credits + Razorpay plan. Only the test build / website APK sets it; Google Play builds leave it off (app.config.js). */
  credits: process.env.EXPO_PUBLIC_BILLING === 'razorpay',
  supabaseUrl,
  supabaseAnonKey,
  googleWebClientId,
  /** Meta (Facebook) App ID. Instagram only opens its Story editor directly for apps that send one; empty = Instagram's own share screen. */
  facebookAppId,
  /** Real Google sign-in (Supabase) only when all three keys are set. Otherwise any tap signs you in. */
  realAuth: Boolean(supabaseUrl && supabaseAnonKey && googleWebClientId),
} as const;
