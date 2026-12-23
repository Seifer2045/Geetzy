# Releasing Geetzy on Google Play (EAS Build)

EAS project: **@geetzy/geetzy** — https://expo.dev/accounts/geetzy/projects/geetzy (ID `6cda55e7-3b26-4d60-9f21-78326cdc1ce6`).

## What is set up (2026-12-07)
- `mobile/eas.json`: profiles `development` (dev client APK), `preview` (test APK), `production` (Play `.aab`, version code counted by EAS: `appVersionSource: remote` + `autoIncrement`). Submit goes to the **internal** track as a **draft**.
- EAS environment variables (expo.dev → project → Environment variables; production + preview + development): `EXPO_PUBLIC_USE_MOCK=false`, `EXPO_PUBLIC_API_URL`, `EXPO_PUBLIC_SUPABASE_URL`, `EXPO_PUBLIC_SUPABASE_ANON_KEY`, `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID`, and the FILE `GOOGLE_SERVICES_JSON` (Firebase, push). `mobile/.env` and `google-services.json` are git-ignored, so EAS never sees them: change values on expo.dev (or `eas env:create … --force`), not only in `.env`.
- `mobile/app.config.js` stops a `production` build that would ship in mock mode, with an http API, or without the login keys / Firebase file.
- Android permissions: only INTERNET, VIBRATE, POST_NOTIFICATIONS and storage on Android ≤ 12. READ_MEDIA_* / RECORD_AUDIO / CAMERA / SYSTEM_ALERT_WINDOW are blocked (`android.blockedPermissions`): Play asks for a declaration for photo/video access, and the app does not need it (the photo picker and "Save to gallery" need no permission on Android 13+).

## 1. First build (run it yourself: it asks one question)
```powershell
cd D:\Geetzy\mobile
npx eas-cli whoami        # must be the Expo account that owns @geetzy (or a member of it)
npx eas-cli build -p android --profile production
```
"Entity not authorized: AppEntity[6cda55e7-…]" = you are logged in as another Expo account (seen 2026-12-09: `devcasamed`). Fix: `npx eas-cli logout` → `npx eas-cli login` with the geetzy account, or add your account to the `geetzy` organisation on expo.dev (Settings → Members).
Before release builds: `npx expo-doctor` must say 20/20 (EAS runs it too); `npx expo install --fix` fixes version mismatches.
Answer **Yes** to "Generate a new Android Keystore?". EAS keeps the key safe (back it up: `npx eas-cli credentials` → Android → production → Download).
For a quick install on your phone first: `--profile preview` (an APK you can open from the link).

## 2. Google sign-in in the store app (must do, or sign-in fails with DEVELOPER_ERROR)
Google only accepts sign-ins from apps whose signing key it knows.
1. SHA-1 of the EAS key: `npx eas-cli credentials` → Android → production → "SHA1 Fingerprint".
2. SHA-1 of Google's key: Play Console → your app → Test and release → App integrity → **App signing key certificate** (after the first upload).
3. Google Cloud console (the project of the web client ID `1039953447909-…`) → APIs & Services → Credentials → **Create credentials → OAuth client ID → Android**, package `com.geetzy.app`, one client per SHA-1 (both above). Keep the existing Web client: the app still uses that ID.

**Seen 2026-12-10:** internal testers got "Google sign-in is not set up for this build (package name or SHA-1 does not match)" because the Play **app signing key** SHA-1 was not registered. Points to remember:
- Testers install the copy that **Google re-signs** with the Play app signing key, not with the EAS key. So the Play app signing SHA-1 is the one that matters for every Play install (internal, closed, production).
- Create the clients in the Google Cloud project **1039953447909**, the one that owns the Web client ID (the number at the start of the ID = project number). Either way works: Google Cloud → Credentials → Android client, or the **Firebase project with that project number** → Project settings → Android app `com.geetzy.app` → Add fingerprint (Firebase makes the Android clients). Firebase `geetzy-f1abc` (push, `google-services.json`) is a **different** project (803306706942): SHA-1s added there do NOT fix Google sign-in.
- Known SHA-1 of the EAS upload key: `40:13:E4:F6:1B:86:9C:1E:AB:D3:F1:93:2E:2D:79:95:22:95:0A:B5` (read from the 2026-12-09 `.aab` with `keytool -printcert -jarfile <file>.aab`).
- **The real cause (found 2026-12-11 with `apksigner verify --print-certs -v` on the Play "Signed, universal APK"):** Play signs with a quantum-ready **v3.2 hybrid** key (classical `31:0E…02:E7` + PQC `84:90…8B:9C`) that Android uses **only on Android 17+ (minSdk 37)**. Every phone on Android 16 or older sees the **v3.0 signer** = the "Previous app signing key" on the App signing page: SHA-1 **`F1:06:FE:2F:09:35:BF:6B:A2:B7:CA:D4:BE:8D:8F:0C:BF:22:43:FA`** (SHA-256 `4B:82:41:05:…:79:91`). The App signing page only shows the new key's SHA-1 up front, so register the previous key too. To check any release: App bundle explorer → version → Downloads → Signed, universal APK → `apksigner verify --print-certs -v 3.apk` and register EVERY "Signer" SHA-1 (skip "Source Stamp").
- A side-loaded Play APK shows "Get this app from Play" (Automatic protection), so test sign-in with a real tester install.
- Project 1039953447909 is called **"My First Project"** in Google Cloud (Google Auth Platform → Clients). One SHA-1 per Android client: add a new client per key, never edit the existing ones.
- Needed Android clients in project 1039953447909, all with package `com.geetzy.app`: (a) the Play app signing key SHA-1s (2026-12-10: `31:0E:69:56:6D:3C:71:6C:16:FE:77:A8:16:00:1A:C4:6D:7E:02:E7`, `84:90:AA:02:99:30:8B:CF:97:BB:33:9C:1E:8E:34:6D:74:84:8B:9C`; Play Console → Protected with Play → Play Store protection → Play app signing, or `/keymanagement`), (b) the EAS upload key SHA-1 above, (c) the debug key SHA-1 `5E:8F:16:06:2E:A3:CD:2C:4A:0D:54:78:76:BA:A6:F3:8C:AB:F6:25` ("Android client 1", for `npx expo run:android`).
- After adding a client, wait 5–30 minutes. Testers do **not** need a new build or an update: just tap "Continue with Google" again.
- If you ever reset the EAS keystore, or Play gives you a new app signing key, add its SHA-1 here the same day.
- **Checklist before every new Play track or app:** the Play app signing SHA-1 is on the Credentials page as an Android client.

## 3. Play Console
1. Create the app (name Geetzy, default language English (India), App, Free).
2. Upload the first `.aab` by hand (Internal testing → Create release). Later ones: `npx eas-cli submit -p android --latest` (needs a Google service-account JSON key: https://docs.expo.dev/submit/android/).
3. **New personal developer account?** Google requires a **closed test with at least 12 testers for 14 days** before you can apply for production.
4. App content forms:
   - **Privacy policy URL**: `https://geetzy-admin.vercel.app/privacy` (public, no login; Hindi: `?lang=hi`). Terms: `/terms`. Text changes: `node scripts/legal-md.cjs` in `mobile/`, then deploy the admin.
   - **App access**: sign-in needed → give reviewers the test phone `9999999955`, OTP `123456`.
   - **Account deletion**: in-app (Profile → Delete account) + **Delete account URL `https://geetzy-admin.vercel.app/delete-account`** (public page: in-app steps, email request without the app, what is deleted / kept; Hindi `?lang=hi`).
   - **Data safety**: collects name, email, phone (test login), date of birth, photos (to make the video, kept until account deletion), purchase history, push token (Firebase); shared with service providers (Supabase, Shotstack, ElevenLabs, Firebase); encrypted in transit; users can delete.
   - **Target audience**: 18+. **Content rating** questionnaire. **Ads**: none.
5. Store listing: icon 512×512, feature graphic 1024×500, at least 2 phone screenshots, short + full description.

## Before charging real money
- Payments are still **fake**: the server has `ALLOW_FAKE_PAYMENTS=true`, so every user gets the HD video for free. Google Play Billing (`/payments/verify` with the real purchase token) must be built before turning that off (CLAUDE.md "Next steps" 2).
- Phone sign-in accepts only the test number; other users get "declined". Hide the button for the public launch or add a real SMS provider.
