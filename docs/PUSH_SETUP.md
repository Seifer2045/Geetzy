# Push notifications setup (Firebase Cloud Messaging)

Push notifications use **Firebase Cloud Messaging (FCM)**. The backend sends them itself (no Expo push service).
You need one Firebase project. It is free.

Until you finish these steps:
- the app still works;
- the Notifications screen, pop-ups and scratch cards still work (they come from our API, not from FCM);
- only the pushes to the phone are skipped.

## 1. Create the Firebase project
1. Open https://console.firebase.google.com and sign in with the Google account that owns the Play Console.
2. **Add project** → name it `Geetzy` → you can turn Google Analytics **off** (we don't use it) → **Create project**.

## 2. Add the Android app
1. On the project home page, click the **Android** icon ("Add app").
2. **Android package name:** `com.geetzy.app` (it must match exactly).
3. **App nickname:** Geetzy. **SHA-1:** leave it empty (push doesn't need it).
4. Click **Register app**, then **Download google-services.json**.
5. Skip the remaining steps in the wizard ("Add Firebase SDK" etc.). Expo does that part for us.

## 3. Put `google-services.json` in the app
- Copy the file to `D:\Geetzy\mobile\google-services.json` (next to `app.json`).
- It is in `.gitignore`. Don't commit it.
- `mobile/app.config.js` sees the file and adds it to the build by itself.

## 4. Give the backend its key (service account)
1. In Firebase: ⚙ **Project settings** → **Service accounts** tab → **Generate new private key** → **Generate key**.
   A `.json` file downloads. Treat it like a password.
2. Put it in `backend/.env` as **one line**. Pick either option:
   - **Option A (easiest):** base64. In PowerShell:
     ```powershell
     [Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\Users\HP\Downloads\geetzy-xxxx.json"))
     ```
     Paste the output: `FIREBASE_SERVICE_ACCOUNT=eyJ0eXBlIjoi...`
   - **Option B:** the JSON itself on one line (all line breaks removed). The `\n` inside the `private_key` stay as they are.
3. Send it to Vercel: `cd D:\Geetzy\backend; powershell -ExecutionPolicy Bypass -File .\scripts\push-env.ps1`
   (`FIREBASE_SERVICE_ACCOUNT` is in its secret list).
4. Optional: `PLAY_STORE_URL=https://play.google.com/store/apps/details?id=com.geetzy.app`. This is the "Update now" link in
   update pop-ups. If it is empty, the app opens the Play Store page for `com.geetzy.app` anyway.
5. Delete the downloaded key file once it is saved.

The API used is "Firebase Cloud Messaging API (V1)". New projects have it **on** by default. If a test push says
`PERMISSION_DENIED`, open **Project settings → Cloud Messaging** and enable it.

## 5. Database + deploy
1. Apply `supabase/migrations/20261218000000_notifications.sql`. It adds the tables `devices`, `campaigns`, `notifications`,
   `popup_states` and `user_rewards`, plus `profiles.push_enabled`.
2. Deploy the backend: `cd D:\Geetzy\backend; npx vercel --prod`.
3. Deploy the admin: the sidebar gets **Notifications**.

Do steps 1–2 in this order: the new backend reads `profiles.push_enabled`.

## 6. Rebuild the app (native change)
`expo-notifications` and the Firebase file are native, so a JS reload is not enough:
```powershell
cd D:\Geetzy\mobile
npx expo prebuild
npx expo run:android
```
After `prebuild`, re-add `cmake.dir` to `mobile/android/local.properties` if it was lost (see CLAUDE.md, "Windows build").

## 7. Test
1. Open the app on the phone and sign in. Use the same Google account you use for the admin.
2. Allow notifications: the "Know when your video is ready" sheet, or Profile → Notifications toggle.
3. In the admin: **Notifications → New notification**. Write a title, add a picture if you like, then **Send test to me**.
   - "Sent to 1 of 1 phone" means it went out. The push should arrive within seconds.
   - "No phone found" means the app has not registered yet. Open it once more and check the permission.
4. Tap the push. The app should open the screen you picked.
5. Make a video. When the preview is ready, a "…is ready" push arrives (for example "Asha's video is ready").

## How it works (short)
- **Registering:** the app asks Android for its FCM token and sends it to `POST /devices` with the app version.
  Signing out deletes it (`DELETE /devices/{token}`). FCM tokens that stop working are switched off automatically.
- **Sending:** the backend signs a short JWT with the service-account key, swaps it for a Google access token (cached for
  about 55 minutes) and calls `POST https://fcm.googleapis.com/v1/projects/{id}/messages:send`. It sends up to 20 at
  a time.
- **Large sends** go in pages within a time budget. The every-minute sweep carries on where the last page stopped, so
  big audiences and scheduled sends need no extra cron job.
- **Channel:** Android channel `geetzy` (high importance). Small icon: `assets/images/notification-icon.png`. Colour:
  `#FF4D8D`. The picture the admin uploads is the "big picture".
