# Credits + Razorpay plan: setup (test mode)

Decision and reasons: ADR-019 and ADR-020 in `docs/ARCHITECTURE.md`. The numbers below are the first values: prices, credits, days and paywall texts are changed in **admin → Plans & pricing** (super admin), without a deploy or app update.

| Rule | Value |
|---|---|
| 1 video (any template, finished HD) | 50 credits |
| First video | free, once per account |
| Trial | ₹49 = 100 credits, 7 days, once per account |
| Monthly (autopay) | ₹299 = 600 credits |

**Never upload a Razorpay build to Google Play.** Google generally requires its own billing for digital credits. `app.config.js` stops an EAS `production` build when `EXPO_PUBLIC_BILLING` is not `off`.

## 1. Razorpay dashboard (switch it to Test mode)
1. Make sure **Subscriptions** is available. If not, ask Razorpay support to turn it on.
2. **API Keys** → generate a test key. The id starts with `rzp_test_`.
3. **Webhooks** → add `https://geetzy-api.vercel.app/webhooks/razorpay` with a long random secret. Select all `subscription.*` events.

## 2. Backend
Put these in `backend/.env` yourself. Never paste the secret in a chat or commit it.
```
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=      # the secret typed in the webhook form
CREDITS_MODE=optin
```
The backend makes the Razorpay plans itself: one per monthly price, for test and live keys separately (`billing_offers.plan_id_test` / `plan_id_live`).

Then, in this order:
1. Run `supabase/migrations/20261228000000_credits.sql` in the Supabase SQL editor. It removes old free videos and unused vouchers. The old values stay in `backup_free_credits_20261228` and `backup_user_rewards_20261228`.
2. Run `supabase/migrations/20261229000000_billing_offers.sql` **before** deploying the backend: the new code needs the `billing_offers` table for every video made with credits.
3. Copy the env values to Vercel (`scripts\push-env.ps1`) and deploy the backend, then the admin.

`CREDITS_MODE`:
| Value | Who uses credits |
|---|---|
| `off` | nobody |
| `optin` | only builds that send `X-Geetzy-Billing: credits` (the Play test stays free) |
| `on` | everybody. Needed for a real launch: with `optin` an old build makes free videos |

## 3. App (test build)
In `mobile/.env`: `EXPO_PUBLIC_BILLING=razorpay`, then `npx expo run:android`. The flag also decides whether the Razorpay SDK is built in (`react-native.config.js`), so changing it needs a new native build.
A Play copy of Geetzy on the phone has a different signature: uninstall it before installing the test build.

## 4. Test
Test cards from Razorpay's docs: Visa `4718 6091 0820 4366`, Mastercard `5104 0155 5555 5558`, any future date and any CVV.
1. First video: free, HD, no watermark.
2. Second video: paywall → trial → 100 credits → video → 50 left.
3. Razorpay dashboard → the subscription → **Charge this now**: +600 credits.
4. Close the checkout without paying: no credits, the draft is still there.
5. Cancel: no next payment, credits work until the shown date.
6. Admin → Plans & pricing: change the trial price. The paywall shows it when it opens again. A subscriber still sees their old price in Credits & plan.
7. Change the price while the paywall is open, then tap the button: the app shows the new price instead of taking the old one.

Payments are fake in test mode, but **videos are not**: Shotstack and ElevenLabs use paid keys.

## 5. When something is wrong
- **Paid but no credits:** open Credits & plan again. `GET /billing` asks Razorpay about an open checkout. Credits are given once per payment id, so repeating is safe.
- **Webhook errors:** Razorpay → Webhooks shows each delivery. 400 = the secret does not match.
- **Support:** admin → Users → the user → tabs *Credits* and *Plan payments*. Blocking or deleting a user stops their autopay first.

## 6. Before real money
- [ ] Decide: Play Billing in the Play app, or Razorpay only outside Play
- [ ] Terms and Refund Policy (English + Hindi) say "no subscriptions" and "Google Play Billing": change both
- [ ] KYC, live key + live webhook (the live plan is made by itself), `RAZORPAY_LIVE=true`, `CREDITS_MODE=on`
- [ ] Free video abuse: a deleted and re-created account gets a new free video
- [ ] Income is about ₹25 per video before Razorpay fees and GST: check the real cost per video
