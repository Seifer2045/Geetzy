import { useCallback, useEffect } from 'react';
import { useIsFocused } from 'expo-router';
import * as Haptics from 'expo-haptics';
import { create } from 'zustand';

/**
 * Card previews play ONLY when the user long-presses a card ("peek"), once, never on their own (2026-12-05: autoplay +
 * looping downloaded the preview videos again and again and used up the Supabase data limit). One card at a time.
 */
const usePeekStore = create<{ id: string | null }>(() => ({ id: null }));

/** Stops whatever card is playing (scroll start, leaving the screen, the video ending). */
export const stopPeek = () => {
  if (usePeekStore.getState().id !== null) usePeekStore.setState({ id: null });
};

/** For a Screen's scrollProps: scrolling stops the peek. */
export const peekScrollProps = { onScrollBeginDrag: stopPeek } as const;

/**
 * `canPlay` = the card has a video. `start` goes on the card's onLongPress; `playing` goes to PreviewMedia, and its
 * `onEnd` to `stop`. Stops by itself when the screen loses focus or the card unmounts.
 */
export const usePeek = (id: string, canPlay: boolean) => {
  const active = usePeekStore((s) => s.id === id);
  const focused = useIsFocused();

  useEffect(() => {
    if (active && !focused) stopPeek();
  }, [active, focused]);
  useEffect(
    () => () => {
      if (usePeekStore.getState().id === id) stopPeek();
    },
    [id],
  );

  const start = useCallback(() => {
    if (!canPlay) return;
    void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    usePeekStore.setState({ id });
  }, [canPlay, id]);

  return { playing: active && focused && canPlay, start, stop: stopPeek };
};
