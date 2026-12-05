// Strings for shared components in src/components. `hi` must have every key of `en` (tsc checks it).
const en = {
  tabs: { home: 'Home', explore: 'Explore', library: 'Library', profile: 'Profile' },
  createGift: 'Create a new gift',
  /** AnimatedSplash. The footer is "<madeBefore> ♥ <madeAfter>" (Hindi puts the words in another order). */
  splash: {
    tagline: 'Songs that say it for you',
    loading: (app: string) => `${app} is loading`,
    madeBefore: 'Made with',
    madeAfter: 'in India',
  },
  /** StepRail segment (screen reader). */
  stepRail: {
    a11y: (step: number, total: number, label: string, done: boolean) =>
      `Step ${step} of ${total}, ${label}${done ? ', done' : ''}`,
  },
  songPlayer: { play: 'Play your song', pause: 'Pause your song' },
  templateCard: {
    hot: 'Hot',
    a11y: (name: string) => `${name} template`,
    peekHint: 'Long-press to play the preview',
    /** "3–5 photos" */
    meta: (photos: string) => `${photos} photos`,
  },
  templateGrid: { loading: 'Loading templates' },
};

const hi: typeof en = {
  tabs: { home: 'होम', explore: 'खोजें', library: 'लाइब्रेरी', profile: 'प्रोफ़ाइल' },
  createGift: 'नया गिफ़्ट बनाएँ',
  splash: {
    tagline: 'आपके दिल की बात, एक गाने में',
    loading: (app) => `${app} लोड हो रहा है`,
    madeBefore: 'भारत में',
    madeAfter: 'से बना',
  },
  stepRail: {
    a11y: (step, total, label, done) => `स्टेप ${step} / ${total}, ${label}${done ? ', पूरा हुआ' : ''}`,
  },
  songPlayer: { play: 'अपना गाना चलाएँ', pause: 'अपना गाना रोकें' },
  templateCard: {
    hot: 'हॉट',
    a11y: (name) => `${name} टेम्पलेट`,
    peekHint: 'प्रीव्यू चलाने के लिए दबाकर रखें',
    meta: (photos) => `${photos} फ़ोटो`,
  },
  templateGrid: { loading: 'टेम्पलेट लोड हो रहे हैं' },
};

export default { en, hi };
