// Strings for the "legal" area. `hi` must have every key of `en` (tsc checks it).
// `ui` = the words of LegalDocView itself (the document text lives in src/content).
const en = {
  ui: {
    overline: 'Legal',
    lastUpdated: (date: string) => `Last updated ${date}`,
    onThisPage: 'On this page',
    atAGlance: 'At a glance',
    sections: (n: number) => `${n} sections`,
    questionTitle: 'Still have a question?',
    questionText: 'Write to us and a real person from our team will reply, usually within a day.',
    emailUs: 'Email us',
    /** The switch between the Hindi translation and the English original (each in its own script). */
    readIn: { en: 'Read in English', hi: 'हिन्दी में पढ़ें' },
  },
};

const hi: typeof en = {
  ui: {
    overline: 'कानूनी',
    lastUpdated: (date) => `आख़िरी अपडेट: ${date}`,
    onThisPage: 'इस पेज पर',
    atAGlance: 'एक नज़र में',
    sections: (n) => `${n} सेक्शन`,
    questionTitle: 'अभी भी कोई सवाल है?',
    questionText: 'हमें लिखें, हमारी टीम का कोई असली इंसान जवाब देगा, ज़्यादातर एक दिन के अंदर।',
    emailUs: 'हमें ईमेल करें',
    readIn: { en: 'Read in English', hi: 'हिन्दी में पढ़ें' },
  },
};

export default { en, hi };
