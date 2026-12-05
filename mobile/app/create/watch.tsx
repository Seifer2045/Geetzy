import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import { useEvent } from 'expo';
import { StatusBar } from 'expo-status-bar';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { VideoView } from 'expo-video';
import { usePlayOnce } from '@/hooks/usePlayOnce';
import { useSafeVideoPlayer } from '@/hooks/useSafeVideoPlayer';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useTemplate } from '@/api/hooks';
import type { Template } from '@/api/types';
import { AppText, Button, Icon, IconButton, PlayGlyph, PressableScale } from '@/components';
import { useT } from '@/i18n';
import { colors, screenPadding } from '@/theme';

/** "0:07" style time label. */
const clock = (sec: number) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, '0')}`;

/** Full-screen sample video of a template. Plays once with sound (no loop), tap to pause / play, Replay at the end.
 * Kept on the phone after the first download (the same file as the card's long-press peek). */
const TemplateVideo = ({ uri, fallbackSec }: { uri: string; fallbackSec: number }) => {
  const tr = useT();
  const source = useMemo(() => ({ uri, useCaching: true }), [uri]);
  const player = useSafeVideoPlayer(source, (p) => {
    p.loop = false;
    p.timeUpdateEventInterval = 0.25;
    p.play();
  });
  const { isPlaying, ended, toggle } = usePlayOnce(player);
  const { status } = useEvent(player, 'statusChange', { status: player.status });
  const { currentTime } = useEvent(player, 'timeUpdate', {
    currentTime: player.currentTime,
    currentLiveTimestamp: null,
    currentOffsetFromLive: null,
    bufferedPosition: 0,
  });
  const duration = player.duration > 0 ? player.duration : fallbackSec;
  const progress = Math.min(1, Math.max(0, currentTime / duration));

  if (status === 'error') {
    return <Message text={tr.create.playError} onRetry={() => player.replace(source)} />;
  }

  return (
    <>
      <PressableScale
        onPress={toggle}
        style={StyleSheet.absoluteFill}
        scaleTo={1}
        accessibilityRole="button"
        accessibilityLabel={ended ? tr.common.playAgain : isPlaying ? tr.create.pausePreview : tr.create.playPreview}
      >
        <VideoView player={player} style={StyleSheet.absoluteFill} contentFit="contain" nativeControls={false} />
        {status !== 'readyToPlay' ? (
          <View style={styles.center}>
            <ActivityIndicator color={colors.pink} size="large" />
          </View>
        ) : ended ? (
          <View style={[styles.center, { gap: 10 }]}>
            <View style={styles.play}>
              <Icon name="refresh" size={28} color={colors.text} />
            </View>
            <AppText variant="label">{tr.common.playAgain}</AppText>
          </View>
        ) : !isPlaying ? (
          <View style={styles.center}>
            <View style={styles.play}>
              <PlayGlyph size={26} />
            </View>
          </View>
        ) : null}
      </PressableScale>
      <Progress progress={progress} current={currentTime} total={duration} />
    </>
  );
};

const Progress = ({ progress, current, total }: { progress: number; current: number; total: number }) => {
  const insets = useSafeAreaInsets();
  return (
    <View pointerEvents="none" style={[styles.bottom, { paddingBottom: insets.bottom + 20 }]}>
      <LinearGradient colors={['rgba(0,0,0,0)', 'rgba(0,0,0,0.6)']} style={StyleSheet.absoluteFill} />
      <View style={styles.track}>
        <View style={[styles.fill, { width: `${progress * 100}%` }]} />
      </View>
      <AppText variant="micro" color="muted">{`${clock(current)} / ${clock(total)}`}</AppText>
    </View>
  );
};

const Message = ({ text, onRetry }: { text: string; onRetry?: () => void }) => {
  const tr = useT();
  return (
    <View style={[styles.center, { paddingHorizontal: screenPadding * 2, gap: 16 }]}>
      <AppText variant="body" align="center" color="muted">
        {text}
      </AppText>
      {onRetry ? <Button label={tr.common.tryAgain} variant="glass" onPress={onRetry} /> : null}
    </View>
  );
};

const Body = ({ t }: { t: Template }) => {
  const tr = useT();
  const url = t.previewUrl?.startsWith('http') ? t.previewUrl : null; // mock data has no real file
  if (!url) {
    return (
      <>
        <LinearGradient colors={t.colors} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} />
        {t.thumbUrl ? <Image source={{ uri: t.thumbUrl }} contentFit="contain" style={StyleSheet.absoluteFill} /> : null}
        <View style={[StyleSheet.absoluteFill, { backgroundColor: colors.scrim }]} />
        <Message text={tr.create.previewNotReady} />
      </>
    );
  }
  if (t.previewType === 'image') {
    return <Image source={{ uri: url }} contentFit="contain" style={StyleSheet.absoluteFill} accessibilityLabel={tr.create.sample(t.name)} />;
  }
  return <TemplateVideo uri={url} fallbackSec={t.durationSec} />;
};

export default function WatchTemplate() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const tr = useT();
  const insets = useSafeAreaInsets();
  const { data: t, isLoading } = useTemplate(id);
  const [ready, setReady] = useState(false);

  // Mount the player after the open animation so the transition stays smooth.
  useEffect(() => {
    const timer = setTimeout(() => setReady(true), 120);
    return () => clearTimeout(timer);
  }, []);

  return (
    <View style={styles.root}>
      <StatusBar hidden />
      {isLoading || !ready ? (
        <View style={styles.center}>
          <ActivityIndicator color={colors.pink} size="large" />
        </View>
      ) : t ? (
        <Body t={t} />
      ) : (
        <Message text={tr.create.notFound} />
      )}
      <View style={[styles.top, { top: insets.top + 12 }]}>
        <IconButton icon="close" label={tr.create.closePreview} size={40} tone="dark" onPress={() => router.back()} />
        {t ? (
          <AppText variant="label" numberOfLines={1} style={{ flex: 1 }}>
            {t.name}
          </AppText>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  center: { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0, alignItems: 'center', justifyContent: 'center' },
  top: { position: 'absolute', left: screenPadding, right: screenPadding, flexDirection: 'row', alignItems: 'center', gap: 12 },
  play: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: 'rgba(255,255,255,0.22)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.4)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingLeft: 3,
  },
  bottom: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: screenPadding, paddingTop: 40, gap: 8 },
  track: { height: 3, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.25)', overflow: 'hidden' },
  fill: { height: 3, borderRadius: 2, backgroundColor: colors.text },
});
