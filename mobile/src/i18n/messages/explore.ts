// Strings for the Explore tab. `hi` must have every key of `en` (tsc checks it).
const en = {
  title: 'Explore',
  filters: 'Filters',
  searchPlaceholder: 'Search templates, songs, moods',
  searchLabel: 'Search templates',
  all: 'All',
  collection: 'COLLECTION',
  /** Featured-card titles per category slug (typed one after another); other categories use their own name. */
  collectionTitles: {
    anniversary: 'Shaadi Season',
    birthday: 'Birthday Bash',
    apology: 'Couple Goals',
    festival: 'Festive Vibes',
  } as Record<string, string>,
  collectionA11y: (title: string) => `${title} collection`,
  resultsFor: (q: string) => `Results for “${q}”`,
  topThisWeek: 'Top this week',
  noResults: 'No templates found. Try another word.',
};

const hi: typeof en = {
  title: 'एक्सप्लोर',
  filters: 'फ़िल्टर',
  searchPlaceholder: 'टेम्पलेट, गाने, मूड खोजें',
  searchLabel: 'टेम्पलेट खोजें',
  all: 'सभी',
  collection: 'कलेक्शन',
  collectionTitles: {
    anniversary: 'शादी सीज़न',
    birthday: 'बर्थडे बैश',
    apology: 'कपल गोल्स',
    festival: 'त्योहार की रौनक',
  },
  collectionA11y: (title) => `${title} कलेक्शन`,
  resultsFor: (q) => `“${q}” के नतीजे`,
  topThisWeek: 'इस हफ़्ते के टॉप',
  noResults: 'कोई टेम्पलेट नहीं मिला। कोई और शब्द आज़माएँ।',
};

export default { en, hi };
