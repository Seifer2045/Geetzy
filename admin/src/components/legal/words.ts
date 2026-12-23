// Words of the public legal pages (/terms, /privacy, /refunds, /delete-account). Copied from mobile/src/i18n/messages/legal.ts `ui`:
// keep the two in step. The document text itself comes from src/content/legal.json (generated, see LegalPage).
export type LegalLang = 'en' | 'hi';
export type LegalDocKey = 'terms' | 'privacy' | 'refunds' | 'delete-account';
export const LEGAL_DOCS: readonly LegalDocKey[] = ['terms', 'privacy', 'refunds', 'delete-account'];
/** Links in the page header (kept to 3 so it fits a phone); the footer links every other document. */
export type NavDocKey = 'terms' | 'privacy' | 'refunds';
export const NAV_DOCS: readonly NavDocKey[] = ['terms', 'privacy', 'refunds'];

export const words = {
  en: {
    overline: 'Legal',
    lastUpdated: (date: string) => `Last updated ${date}`,
    onThisPage: 'On this page',
    sections: (n: number) => `${n} sections`,
    questionTitle: 'Still have a question?',
    questionText: 'Write to us and a real person from our team will reply, usually within a day.',
    emailUs: 'Email us',
    readIn: 'हिन्दी में पढ़ें',
    nav: { terms: 'Terms', privacy: 'Privacy', refunds: 'Refunds' },
    atAGlance: 'At a glance',
    rights: (year: number, owner: string) => `© ${year} ${owner}. All rights reserved.`,
    mailSubject: (app: string) => `${app}: question about the legal terms`,
    backToTop: 'Back to top',
  },
  hi: {
    overline: 'कानूनी',
    lastUpdated: (date: string) => `आख़िरी अपडेट: ${date}`,
    onThisPage: 'इस पेज पर',
    sections: (n: number) => `${n} सेक्शन`,
    questionTitle: 'अभी भी कोई सवाल है?',
    questionText: 'हमें लिखें, हमारी टीम का कोई असली इंसान जवाब देगा, ज़्यादातर एक दिन के अंदर।',
    emailUs: 'हमें ईमेल करें',
    readIn: 'Read in English',
    nav: { terms: 'नियम', privacy: 'प्राइवेसी', refunds: 'रिफ़ंड' },
    atAGlance: 'एक नज़र में',
    rights: (year: number, owner: string) => `© ${year} ${owner}. सर्वाधिकार सुरक्षित।`,
    mailSubject: (app: string) => `${app}: कानूनी शर्तों के बारे में सवाल`,
    backToTop: 'ऊपर जाएँ',
  },
} satisfies Record<LegalLang, unknown>;
