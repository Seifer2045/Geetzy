// App brand. If the name ever changes, update it here and in app.json.
export const brand = {
  name: 'Geetzy',
  tagline: 'Songs that say it for you',
  supportEmail: 'factoryofapps.info@gmail.com',
  version: '1.0.0',
  /** Used by the Terms & Conditions and Privacy Policy (src/content/legal.ts). */
  legal: {
    owner: 'Factory of Apps',
    city: 'Gurugram, Haryana',
    address: 'JSR Apartment, Sector 28, Gurugram, Haryana 122002, India',
    /** Optional phone: left out of the documents while empty. */
    phone: '+91 86022 54165',
    /** Optional GST number: left out of the documents while empty. */
    gstin: '',
    effectiveDate: '3 December 2026',
  },
  /**
   * Public website (the admin Vercel project). /terms + /privacy need no login: the app shows them in a WebView
   * (`LegalWebView`) and Play Console uses /privacy. `EXPO_PUBLIC_WEB_URL` overrides it (e.g. a local `next dev`).
   */
  webUrl: (process.env.EXPO_PUBLIC_WEB_URL || 'https://geetzy-admin.vercel.app').replace(/\/+$/, ''),
} as const;

/** The public legal page in the app's language. `embed=1` hides the site's own header + footer (the app has a TopBar). */
export type LegalDocKey = 'terms' | 'privacy' | 'refunds';
export const legalUrl = (doc: LegalDocKey, lang: 'en' | 'hi') =>
  `${brand.webUrl}/${doc}?${lang === 'hi' ? 'lang=hi&' : ''}embed=1`;
