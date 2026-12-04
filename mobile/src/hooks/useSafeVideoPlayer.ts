import { useEffect, useRef } from 'react';
import { createVideoPlayer, type VideoPlayer, type VideoSource } from 'expo-video';

/**
 * How long a player stays alive after its screen/card unmounts. On Android (new architecture) the UI thread can still be
 * attaching the player to its view after React has already unmounted it (fast scrolling, quick re-renders). If the
 * player is freed first, expo-video throws "Cannot set prop 'player' … shared object that was already released".
 */
const RELEASE_DELAY_MS = 1500;

const pendingRelease = new Map<VideoPlayer, ReturnType<typeof setTimeout>>();

/**
 * Same as expo-video's `useVideoPlayer`, but the player is paused at once on unmount and only freed a little later,
 * so a view that is still being mounted never gets a released player.
 */
export const useSafeVideoPlayer = (source: VideoSource, setup?: (player: VideoPlayer) => void): VideoPlayer => {
  const ref = useRef<{ player: VideoPlayer; source: VideoSource } | null>(null);
  if (!ref.current) {
    const player = createVideoPlayer(source);
    setup?.(player);
    ref.current = { player, source };
  }
  const { player } = ref.current;

  // Source changed after the first render: load the new file into the same player.
  useEffect(() => {
    const current = ref.current;
    if (!current || current.source === source) return;
    current.source = source;
    player.replaceAsync(source).catch(() => undefined);
  }, [player, source]);

  useEffect(() => {
    // Mounted again before the delayed release ran (StrictMode / fast re-mount): keep using it.
    const timer = pendingRelease.get(player);
    if (timer) {
      clearTimeout(timer);
      pendingRelease.delete(player);
    }
    return () => {
      try {
        player.pause(); // stop sound right away, even though the player lives a bit longer
      } catch {
        // already released
      }
      pendingRelease.set(
        player,
        setTimeout(() => {
          pendingRelease.delete(player);
          try {
            player.release();
          } catch {
            // already released
          }
        }, RELEASE_DELAY_MS),
      );
    };
  }, [player]);

  return player;
};
