import type { Mood, Occasion } from '@/api/types';
import { getT } from '@/i18n';

type LyricsInput = { name: string; funFact: string; occasion: Occasion; mood: Mood; version: number };

const clean = (s: string) => s.trim().replace(/\s+/g, ' ');

const lowerFirst = (s: string) => (s ? s.charAt(0).toLowerCase() + s.slice(1) : s);

const LINES: Record<Occasion, string[][]> = {
  birthday: [
    ['{name}, {name}, the {fact} star,', 'Always shining, the best by far!', 'Candles are lit and the party’s begun,', 'Happy birthday {name}, you’re number one!'],
    ['Hey {name}, it’s your day to glow,', 'The one who {fact}, everybody knows!', 'Cake on the table, music so loud,', 'Happy birthday {name}, make us proud!'],
    ['Dhol is beating, the stars align,', '{name}, the {fact} one, you’re so fine!', 'Another year of laughter and fun,', 'Happy birthday {name}, the chosen one!'],
  ],
  anniversary: [
    ['{name}, my heart still skips a beat,', 'Every day with you is oh so sweet,', 'From the one who {fact} to forever and more,', 'Happy anniversary, you’re the one I adore!'],
    ['Years together, hand in hand,', '{name}, you’re my favourite band,', 'Through every storm and every sun,', 'Happy anniversary, my only one!'],
    ['Filmy love like the movies show,', '{name}, you make my whole world glow,', 'One more year, a million to go,', 'Happy anniversary, I love you so!'],
  ],
  // the "Couple" category (slug 'apology' kept)
  apology: [
    ['{name}, you and me, a perfect pair,', 'The one who {fact}, beyond compare,', 'Every moment, every song,', 'With you, {name}, is where I belong!'],
    ['Chai for two and a sunset view,', '{name}, my whole world is you,', 'Laughing loud and holding tight,', 'Forever us, it feels so right!'],
    ['Thoda sa gussa, bahut sa pyaar,', '{name}, you’re my favourite star,', 'Side by side through every day,', 'Forever us, come what may!'],
  ],
  festival: [
    ['Lights are glowing, sweets are here,', '{name}, the best part of the year,', 'Rangoli colours, joy all around,', 'Happy festival, let love abound!'],
    ['Diyas shining bright tonight,', '{name}, you make everything right,', 'Family, laughter, food and fun,', 'Happy festival to everyone!'],
    ['Drums are rolling, hearts are light,', '{name}, the reason it feels right,', 'Celebrate with all your soul,', 'Happy festival, you make us whole!'],
  ],
};

export const generateLyrics = ({ name, funFact, occasion, version }: LyricsInput): string => {
  const safeName = clean(name) || 'Priya';
  const fact = lowerFirst(clean(funFact)) || 'chai-loving';
  const set = LINES[occasion];
  const lines = set[(version - 1) % set.length] ?? set[0] ?? [];
  return lines.map((l) => l.replaceAll('{name}', safeName).replaceAll('{fact}', fact)).join('\n');
};

/** "Priya’s Birthday Song" / "Priya का बर्थडे गाना" (current app language). */
export const songTitle = (name: string, occasion: Occasion) => {
  const t = getT().song;
  const n = clean(name) || 'Priya';
  return t.songTitle(n, t.songKinds[occasion] ?? t.songKinds.birthday);
};
