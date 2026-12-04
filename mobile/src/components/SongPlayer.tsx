import { useEffect, useMemo } from 'react';
import { StyleSheet, View } from 'react-native';
import { useEvent } from 'expo';
import { useSafeVideoPlayer } from '@/hooks/useSafeVideoPlayer';
import { useT } from '@/i18n';
import { colors } from '@/theme';
import { AppText } from './AppText';
import { PauseGlyph, PlayGlyph } from './Icon';
import { PressableScale } from './PressableScale';
import { makePeaks, Waveform } from './Waveform';

type Props = {
  uri: string;
  durationSec: number;
  width: number;
  /** Play only `startSec`..`startSec + durationSec` of the file (the part the video uses). 0 = the whole file. */
  startSec?: number;
};

/** Plays one short song from a URL (expo-video as an audio player, so no extra native module). */
export const SongPlayer = ({ uri, durationSec, width, startSec = 0 }: Props) => {
  const t = useT();
  const player = useSafeVideoPlayer(uri, (p) => {
    p.loop = false;
    p.timeUpdateEventInterval = 0.2;
    if (startSec > 0) p.currentTime = startSec;
  });
  const { isPlaying } = useEvent(player, 'playingChange', { isPlaying: player.playing });
  const time = useEvent(player, 'timeUpdate', { currentTime: 0, currentLiveTimestamp: null, currentOffsetFromLive: null, bufferedPosition: 0 });
  const peaks = useMemo(() => makePeaks(44, 3), []);
  const windowed = startSec > 0;
  const total = windowed ? durationSec : player.duration > 0 ? player.duration : durationSec;
  const current = Math.min(Math.max(0, time.currentTime - startSec), total);
  const done = total > 0 && current >= total - 0.3;

  // a part of the file: stop at its end, like the video does
  useEffect(() => {
    if (windowed && isPlaying && done) player.pause();
  }, [windowed, isPlaying, done, player]);

  const toggle = () => {
    if (isPlaying) {
      player.pause();
      return;
    }
    if (done || time.currentTime < startSec) player.currentTime = startSec;
    player.play();
  };

  const mmss = (s: number) => `0:${String(Math.floor(s)).padStart(2, '0')}`;

  return (
    <View style={styles.row}>
      <PressableScale
        onPress={toggle}
        style={styles.btn}
        accessibilityRole="button"
        accessibilityLabel={isPlaying ? t.components.songPlayer.pause : t.components.songPlayer.play}
      >
        {isPlaying ? <PauseGlyph size={18} color={colors.bg} /> : <PlayGlyph size={18} color={colors.bg} />}
      </PressableScale>
      <View style={{ flex: 1, gap: 4 }}>
        <Waveform width={width - 44 - 12} height={34} peaks={peaks} progress={total > 0 ? current / total : 0} />
        <View style={styles.times}>
          <AppText variant="micro" color="muted">
            {mmss(current)}
          </AppText>
          <AppText variant="micro" color="muted">
            {mmss(total)}
          </AppText>
        </View>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  btn: { width: 44, height: 44, borderRadius: 22, backgroundColor: colors.text, alignItems: 'center', justifyContent: 'center' },
  times: { flexDirection: 'row', justifyContent: 'space-between' },
});
