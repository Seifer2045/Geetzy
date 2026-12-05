import { useCallback, useState } from 'react';
import { useEvent, useEventListener } from 'expo';
import type { VideoPlayer } from 'expo-video';

/**
 * Videos play once and stop at the end (no loops: each loop could download the file again). `ended` = show a Replay
 * button; `toggle` = tap on the video: replay from the start after the end, otherwise pause / play.
 * The player must have `loop = false`.
 */
export const usePlayOnce = (player: VideoPlayer) => {
  const [ended, setEnded] = useState(false);
  const { isPlaying } = useEvent(player, 'playingChange', { isPlaying: player.playing });
  useEventListener(player, 'playToEnd', () => setEnded(true));

  const toggle = useCallback(() => {
    if (ended) {
      player.currentTime = 0;
      player.play();
      setEnded(false);
    } else if (player.playing) player.pause();
    else player.play();
  }, [ended, player]);

  return { isPlaying, ended, toggle };
};
