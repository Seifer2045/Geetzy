import { useEffect, useMemo, useState } from 'react';

/** Devanagari signs that join the letter before them (matras, nukta, virama, anusvara…), plus ZWJ / ZWNJ. */
const joins = (code: number) =>
  (code >= 0x0900 && code <= 0x0903) ||
  (code >= 0x093a && code <= 0x094f) ||
  (code >= 0x0951 && code <= 0x0957) ||
  (code >= 0x0962 && code <= 0x0963) ||
  code === 0x200c ||
  code === 0x200d;
const VIRAMA = '्';

/**
 * Splits text into the pieces a person sees as one letter, so typing Hindi never shows a lone matra or a half
 * letter: "सीज़न" → ["सी", "ज़", "न"], "क्षमा" → ["क्ष", "मा"]. Latin text = one piece per character.
 */
export const letters = (text: string): string[] => {
  const out: string[] = [];
  for (const ch of Array.from(text)) {
    const last = out[out.length - 1];
    if (last !== undefined && (joins(ch.codePointAt(0) ?? 0) || last.endsWith(VIRAMA))) out[out.length - 1] = last + ch;
    else out.push(ch);
  }
  return out;
};

type Options = {
  /** false = stop where it is (screen not visible). */
  active?: boolean;
  /** Reduce Motion: no typing, the whole word changes every `holdMs + 900` ms. */
  still?: boolean;
  typeMs?: number;
  deleteMs?: number;
  holdMs?: number;
};

type State = { index: number; shown: number; phase: 'type' | 'hold' | 'delete' };

/**
 * Types each word, holds it, erases it and types the next one, in a loop. `index` changes when the next word starts
 * (while the line is empty), so everything that belongs to the word can switch at that moment.
 */
export const useTypewriter = (words: string[], { active = true, still = false, typeMs = 70, deleteMs = 32, holdMs = 2600 }: Options = {}) => {
  const key = words.join('\u0001');
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const pieces = useMemo(() => words.map(letters), [key]);
  const [state, setState] = useState<State>({ index: 0, shown: 0, phase: 'type' });
  const count = pieces.length;
  const index = count ? state.index % count : 0;
  const word = pieces[index] ?? [];

  useEffect(() => {
    if (!active || count === 0) return;
    const next = (s: State): State => ({ index: (s.index + 1) % count, shown: 0, phase: 'type' });
    let wait: number;
    let step: (s: State) => State;
    if (still) {
      if (count < 2) return;
      wait = holdMs + 900;
      step = (s) => ({ ...next(s), shown: Number.MAX_SAFE_INTEGER, phase: 'hold' });
    } else if (state.phase === 'type') {
      if (state.shown >= word.length) {
        wait = 0;
        step = (s) => ({ ...s, phase: 'hold' });
      } else {
        // the first letter waits a little longer, so the switch to a new word reads as a beat
        wait = state.shown === 0 ? 260 : typeMs;
        step = (s) => ({ ...s, shown: s.shown + 1 });
      }
    } else if (state.phase === 'hold') {
      if (count < 2) return; // one word: it just stays
      wait = holdMs;
      step = (s) => ({ ...s, phase: 'delete' });
    } else {
      wait = deleteMs;
      step = (s) => (s.shown <= 1 ? next(s) : { ...s, shown: s.shown - 1 });
    }
    const id = setTimeout(() => setState(step), wait);
    return () => clearTimeout(id);
  }, [state, active, still, count, word.length, typeMs, deleteMs, holdMs]);

  // A new list (language switch, catalogue refresh) starts again from the first word.
  useEffect(() => {
    setState({ index: 0, shown: still ? Number.MAX_SAFE_INTEGER : 0, phase: still ? 'hold' : 'type' });
  }, [key, still]);

  return {
    index,
    text: word.slice(0, Math.min(state.shown, word.length)).join(''),
    /** The full word (for screen readers and layout). */
    full: word.join(''),
    typing: !still && state.phase !== 'hold',
  };
};
