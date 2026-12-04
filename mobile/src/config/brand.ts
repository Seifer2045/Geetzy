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
} as const;
