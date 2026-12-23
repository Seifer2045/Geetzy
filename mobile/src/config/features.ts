/**
 * App-wide switches.
 *
 * freeForAll (TEMPORARY, 2026-12-09): the whole app is free. No pay screen: when a preview is ready the preview screen
 * unlocks the HD video by itself (`POST /payments/verify`; the server's FREE_FOR_ALL records it as ₹0) and goes straight
 * to "Making HD" → share. "Payment history" is hidden in Profile. Set to false (and FREE_FOR_ALL=false on the server)
 * when Google Play Billing goes live: the old pay screen comes back unchanged.
 */
export const features = {
  freeForAll: true,
} as const;
