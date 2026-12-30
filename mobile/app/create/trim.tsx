import { useEffect, useMemo, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { router, useIsFocused } from 'expo-router';
import { useEvent, useEventListener } from 'expo';
import { LinearGradient } from 'expo-linear-gradient';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, { Easing, runOnJS, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import { useTemplate } from '@/api/hooks';
import {
  AppText,
  Button,
  CostLine,
  GlassCard,
  GradientFill,
  Icon,
  IconSwap,
  makePeaks,
  PauseGlyph,
  PlayGlyph,
  PressableScale,
  Screen,
  StickyFooter,
  Toggle,
  TopBar,
  Waveform,
} from '@/components';
import { useFakePlayback } from '@/hooks/useFakePlayback';
import { useSafeVideoPlayer } from '@/hooks/useSafeVideoPlayer';
import { useStartGift } from '@/hooks/useStartGift';
import { useT } from '@/i18n';
import { useCreateFlow } from '@/store/createFlow';
import { colors, enterUp, FONT_CAP_TIGHT, gradients, radius, screenPadding, stagger, useLayout } from '@/theme';
import { clamp, formatTime } from '@/utils/format';

/** Width of the 15 s window on the track (at most; narrow phones get 62% of the track). */
const WINDOW_PX = 200;
const TRACK_H = 88;
/** Length of the fade in / fade out in the preview. */
const FADE_SEC = 1;
/** The server accepts a song this much shorter than the video (backend/app/api/gifts.py). */
const SHORT_OK_SEC = 0.5;

/** Volume at `into` seconds of a `len`-second part, with or without the fades. */
const fadeVolume = (into: number, len: number, fade: boolean) => (fade ? clamp(Math.min(into, len - into) / FADE_SEC, 0, 1) : 1);
const tenth = (s: number) => Math.round(s * 10) / 10;

export default function Trim() {
  const t = useT().trim;
  const flow = useCreateFlow();
  const upload = flow.upload;
  const { data: template } = useTemplate(flow.templateId ?? undefined);
  const { contentWidth, isShort } = useLayout();
  const focused = useIsFocused();
  const { start: startGift, isPending } = useStartGift();

  const clipSec = template?.durationSec ?? 15;

  // ---- The real song file (expo-video works as an audio player, so no extra native module).
  // Mock samples ("mock://…") have no file: they keep the simulated progress.
  const uri = upload?.uri ?? null;
  const realFile = !!uri && !uri.startsWith('mock://');
  const player = useSafeVideoPlayer(realFile ? uri : null, (p) => {
    p.loop = false;
    p.timeUpdateEventInterval = 0.1;
  });
  const { status } = useEvent(player, 'statusChange', { status: player.status });
  const loaded = useEvent(player, 'sourceLoad', null);
  const { isPlaying } = useEvent(player, 'playingChange', { isPlaying: player.playing });

  // ---- Song length: measured from the file (the song screen does not know it).
  const measured = !realFile
    ? 0
    : loaded?.duration && loaded.duration > 0
      ? loaded.duration
      : status === 'readyToPlay' && player.duration > 0
        ? player.duration
        : 0;
  const songLen = Math.floor((measured || upload?.durationSec || 0) * 10) / 10; // 0 = not known yet
  const failed = realFile && status === 'error';
  const known = songLen > 0 && !failed;
  const tooShort = known && songLen + SHORT_OK_SEC < clipSec;

  // Save the real length: it goes to the server, which checks that the chosen part fits inside the song.
  useEffect(() => {
    if (!upload || measured <= 0) return;
    const sec = Math.floor(measured * 10) / 10;
    if (sec !== upload.durationSec) flow.set({ upload: { ...upload, durationSec: sec } });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [measured]);

  const songSec = Math.max(songLen, clipSec); // drawn length (a short song still fills the window)
  const playSec = known ? Math.min(clipSec, songLen) : clipSec; // what the preview plays
  const trackW = contentWidth - screenPadding * 2;
  const windowPx = Math.min(WINDOW_PX, Math.round(trackW * 0.62));
  const pxPerSec = windowPx / clipSec;
  const windowLeft = (trackW - windowPx) / 2;
  const maxStart = Math.max(0, Math.floor((songSec - clipSec) * 10) / 10);
  const peaks = useMemo(() => makePeaks(Math.max(30, Math.round(songSec * 2)), 11), [songSec]);

  const [startSec, setStartSec] = useState(() => clamp(flow.trimStartSec, 0, maxStart));
  const fake = useFakePlayback(playSec);

  // ---- The waveform scrolls under a fixed window as long as the video.
  const toX = (s: number) => windowLeft - s * pxPerSec;
  const tx = useSharedValue(toX(startSec));
  const dragStart = useSharedValue(0);

  // The real length arrived (or the screen size changed): keep the window inside the song.
  useEffect(() => {
    const s = clamp(startSec, 0, maxStart);
    if (s !== startSec) setStartSec(s);
    tx.value = toX(s);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [maxStart, windowLeft, pxPerSec]);

  // ---- Playback of exactly the chosen part
  const [pos, setPos] = useState(0); // seconds played inside the chosen part
  const resumeAfterDrag = useRef(false);
  const dragging = useRef(false);

  const seekTo = (s: number) => {
    setPos(0);
    if (!realFile) {
      fake.seek(0);
      return;
    }
    try {
      player.currentTime = s;
      player.volume = fadeVolume(0, playSec, flow.fade);
    } catch {
      // player already released
    }
  };

  const playFromStart = (s: number) => {
    seekTo(s);
    if (realFile) player.play();
    else if (!fake.playing) fake.toggle();
  };

  const play = () => {
    if (!realFile) {
      if (!fake.playing) fake.toggle();
      return;
    }
    if (!known) return;
    const into = player.currentTime - startSec;
    if (into < 0 || into >= playSec - 0.2) {
      playFromStart(startSec);
      return;
    }
    player.volume = fadeVolume(into, playSec, flow.fade);
    player.play();
  };

  const pause = () => {
    if (realFile) player.pause();
    else fake.stop();
  };

  const playing = realFile ? isPlaying : fake.playing;
  const toggle = () => (playing ? pause() : play());

  useEventListener(player, 'timeUpdate', ({ currentTime }) => {
    if (!player.playing) return;
    const into = currentTime - startSec;
    if (into >= playSec - 0.05) {
      // end of the chosen part: stop and go back to its start, like the video ends
      player.pause();
      seekTo(startSec);
      return;
    }
    setPos(clamp(into, 0, playSec));
    player.volume = fadeVolume(Math.max(0, into), playSec, flow.fade);
  });
  useEventListener(player, 'playToEnd', () => seekTo(startSec));

  // A new part was chosen (buttons, auto-pick, drag): the preview starts again at its beginning.
  useEffect(() => {
    if (!dragging.current) seekTo(startSec); // a drag seeks once, when the finger lifts
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [startSec, playSec]);

  // Fade switched while playing: use the new volume at once.
  useEffect(() => {
    if (realFile && known) player.volume = fadeVolume(pos, playSec, flow.fade);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [flow.fade]);

  // Never keep playing behind another screen (the next screen is pushed on top of this one).
  useEffect(() => {
    if (!focused) pause();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focused]);

  const moveTo = (s: number) => {
    const next = clamp(tenth(s), 0, maxStart);
    setStartSec(next);
    tx.value = withTiming(toX(next), { duration: 250, easing: Easing.out(Easing.cubic) });
  };

  // Dragging pauses the sound; letting go plays the new part if it was playing before.
  const beginDrag = () => {
    dragging.current = true;
    resumeAfterDrag.current = playing;
    pause();
  };
  const endDrag = (s: number) => {
    const next = clamp(s, 0, maxStart);
    dragging.current = false;
    setStartSec(next);
    if (resumeAfterDrag.current) {
      resumeAfterDrag.current = false;
      playFromStart(next);
    } else seekTo(next);
  };

  const minX = toX(maxStart);
  const maxX = toX(0);
  const pan = Gesture.Pan()
    .enabled(known && maxStart > 0)
    .onStart(() => {
      dragStart.value = tx.value;
      runOnJS(beginDrag)();
    })
    .onUpdate((e) => {
      const x = Math.min(maxX, Math.max(minX, dragStart.value + e.translationX));
      tx.value = x;
      runOnJS(setStartSec)(Math.round(((windowLeft - x) / pxPerSec) * 10) / 10);
    })
    .onEnd(() => {
      runOnJS(endDrag)(Math.round(((windowLeft - tx.value) / pxPerSec) * 10) / 10);
    });

  const stripStyle = useAnimatedStyle(() => ({ transform: [{ translateX: tx.value }] }));
  const progress = realFile ? (playSec > 0 ? pos / playSec : 0) : fake.progress;
  const playheadX = windowLeft + progress * (playSec / clipSec) * windowPx;

  const canUse = known && !tooShort;
  const applyPart = () => {
    pause();
    flow.set({ trimStartSec: startSec });
    void startGift();
  };

  const songInfo = failed ? t.couldNotPlay : known ? t.total(formatTime(songLen)) : t.reading;
  const notice = failed
    ? t.failedNotice
    : tooShort
      ? t.tooShort(formatTime(songLen, true), clipSec)
      : known && maxStart === 0
        ? t.wholeSong(formatTime(songLen, true))
        : null;

  return (
    <Screen
      glow="violet"
      contentStyle={{ gap: 16 }}
      footer={
        <StickyFooter>
          <CostLine />
          <Button label={t.useThisPart} loading={isPending} disabled={!canUse} onPress={applyPart} />
        </StickyFooter>
      }
    >
      <TopBar title={t.title(clipSec)} step={3} />
      <View style={styles.pad}>
        {/* Selected file */}
        <Animated.View entering={enterUp(stagger(0))}>
          <GlassCard tone="soft" padding={10} rounded={radius.lg} style={styles.fileRow}>
            <GradientFill colors={['#FF8A5C', '#E0306E']} vertical style={styles.cover}>
              <Icon name="music" size={18} strokeWidth={2} />
            </GradientFill>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ fontSize: 14 }} numberOfLines={1}>
                {upload?.name ?? t.yourSong}
              </AppText>
              <AppText variant="caption" color={failed ? 'danger' : 'muted'} numberOfLines={2} style={{ fontSize: 11 }}>
                {songInfo}
              </AppText>
            </View>
            <PressableScale onPress={() => router.back()} hitSlop={8} style={{ flexShrink: 0 }}>
              <AppText variant="label" color="pinkSoft" maxScale={FONT_CAP_TIGHT}>
                {t.change}
              </AppText>
            </PressableScale>
          </GlassCard>
        </Animated.View>

        {/* Synced video preview */}
        <Animated.View entering={enterUp(stagger(1))} style={{ alignItems: 'center' }}>
          <PressableScale
            onPress={toggle}
            disabled={!known}
            style={[styles.video, isShort && styles.videoShort]}
            accessibilityRole="button"
            accessibilityLabel={playing ? t.pausePreview : t.playPart}
          >
            <LinearGradient colors={template?.colors ?? ['#FFC857', '#B8410E']} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} />
            <LinearGradient colors={gradients.thumbShade} start={{ x: 0, y: 0.5 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} />
            <View style={styles.videoPlay}>
              <IconSwap active={playing} on={<PauseGlyph size={16} color={colors.ink} />} off={<PlayGlyph size={16} color={colors.ink} />} />
            </View>
            <AppText variant="micro" numberOfLines={2} maxScale={1.1} style={styles.videoName}>
              {template?.name ?? t.templateFallback}
            </AppText>
          </PressableScale>
        </Animated.View>

        {/* Trimmer */}
        <Animated.View entering={enterUp(stagger(2))} style={{ gap: 10 }}>
          <View style={styles.lengthBadge}>
            <Icon name="clock" size={12} />
            <AppText variant="micro" style={{ letterSpacing: 0 }}>{t.lengthBadge(clipSec.toFixed(1))}</AppText>
          </View>

          <GestureDetector gesture={pan}>
            <View
              style={[styles.track, { width: trackW }]}
              accessibilityLabel={t.windowA11y(formatTime(startSec, true))}
              accessibilityHint={maxStart > 0 ? t.dragHint : undefined}
            >
              {known ? (
                <Animated.View style={[styles.strip, stripStyle]}>
                  <Waveform width={songLen * pxPerSec} height={70} peaks={peaks} progress={0} barWidth={3} inactiveColor="rgba(255,255,255,0.32)" />
                </Animated.View>
              ) : null}
              <View pointerEvents="none" style={[styles.dim, { left: 0, width: windowLeft }]} />
              <View pointerEvents="none" style={[styles.dim, { left: windowLeft + windowPx, right: 0 }]} />
              <View pointerEvents="none" style={[styles.window, { left: windowLeft, width: windowPx }]}>
                <View style={[styles.handle, { left: -6 }]}>
                  <View style={styles.grip} />
                </View>
                <View style={[styles.handle, { right: -6 }]}>
                  <View style={styles.grip} />
                </View>
              </View>
              {known ? <View pointerEvents="none" style={[styles.playhead, { left: playheadX }]} /> : null}
            </View>
          </GestureDetector>

          <View style={[styles.times, { paddingHorizontal: windowLeft - 8 }]}>
            <AppText variant="label" maxScale={FONT_CAP_TIGHT} style={{ fontSize: 12 }}>
              {formatTime(startSec, true)}
            </AppText>
            <AppText variant="label" maxScale={FONT_CAP_TIGHT} style={{ fontSize: 12 }}>
              {formatTime(startSec + playSec, true)}
            </AppText>
          </View>

          {/* Whole-song overview */}
          <View style={styles.mini}>
            <View style={styles.miniTrack} />
            {known ? (
              <GradientFill
                style={[styles.miniSel, { left: (startSec / songSec) * trackW, width: Math.max(8, (Math.min(clipSec, songLen) / songSec) * trackW) }]}
              />
            ) : null}
          </View>
          <View style={styles.times}>
            <AppText variant="micro" color="faint" style={{ letterSpacing: 0 }}>
              0:00
            </AppText>
            <AppText variant="micro" color="faint" style={{ letterSpacing: 0 }}>
              {known ? formatTime(songLen) : '–:––'}
            </AppText>
          </View>

          {notice ? (
            <AppText variant="caption" color={failed || tooShort ? 'danger' : 'muted'} align="center">
              {notice}
            </AppText>
          ) : null}
        </Animated.View>

        {/* Fine controls (only when there is something to choose) */}
        {known && maxStart > 0 ? (
          <Animated.View entering={enterUp(stagger(3))} style={styles.controls}>
            <PressableScale onPress={() => moveTo(startSec - 1)} style={styles.small} accessibilityLabel={t.back1A11y}>
              <AppText variant="label" maxScale={FONT_CAP_TIGHT}>
                −1s
              </AppText>
            </PressableScale>
            <PressableScale
              onPress={() => moveTo(Math.min(maxStart, songLen * 0.28))}
              haptic="light"
              style={styles.auto}
              accessibilityRole="button"
              accessibilityLabel={t.autoA11y}
            >
              <Icon name="sparkle" size={15} color={colors.pinkSoft} />
              <AppText variant="label" color="pinkSoft" numberOfLines={1} maxScale={FONT_CAP_TIGHT} style={{ flexShrink: 1 }}>
                {t.auto}
              </AppText>
            </PressableScale>
            <PressableScale onPress={() => moveTo(startSec + 1)} style={styles.small} accessibilityLabel={t.forward1A11y}>
              <AppText variant="label" maxScale={FONT_CAP_TIGHT}>
                +1s
              </AppText>
            </PressableScale>
          </Animated.View>
        ) : null}

        <Animated.View entering={enterUp(stagger(4))}>
          <GlassCard tone="soft" padding={14} rounded={radius.lg} style={styles.option}>
            <AppText variant="body" style={{ flex: 1 }}>
              {t.fade}
            </AppText>
            <Toggle value={flow.fade} onChange={(v) => flow.set({ fade: v })} label={t.fadeA11y} />
          </GlassCard>
        </Animated.View>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  pad: { paddingHorizontal: screenPadding, gap: 16 },
  fileRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  cover: { width: 40, height: 40, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  // Short phones get a smaller preview, so the trimmer and the button fit without scrolling.
  videoShort: { width: 80, height: 142 },
  video: { width: 104, height: 184, borderRadius: radius.lg + 2, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' },
  videoPlay: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.text, alignItems: 'center', justifyContent: 'center', paddingLeft: 2 },
  videoName: { position: 'absolute', bottom: 10, left: 10, right: 10, letterSpacing: 0 },
  lengthBadge: { alignSelf: 'center', flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: 'rgba(255,255,255,0.08)', borderRadius: 8, paddingHorizontal: 10, paddingVertical: 4 },
  track: { height: TRACK_H, justifyContent: 'center', overflow: 'hidden', alignSelf: 'center' },
  strip: { position: 'absolute', left: 0, top: (TRACK_H - 70) / 2 },
  dim: { position: 'absolute', top: 0, bottom: 0, backgroundColor: 'rgba(10,10,15,0.55)' },
  window: {
    position: 'absolute',
    top: 0,
    bottom: 0,
    borderRadius: 14,
    borderWidth: 2,
    borderColor: colors.pink,
    backgroundColor: 'rgba(255,77,141,0.10)',
  },
  handle: { position: 'absolute', top: 22, width: 12, height: 44, borderRadius: 6, backgroundColor: colors.text, alignItems: 'center', justifyContent: 'center' },
  grip: { width: 2, height: 16, borderRadius: 1, backgroundColor: 'rgba(26,16,48,0.5)' },
  playhead: { position: 'absolute', top: 0, bottom: 0, width: 2, borderRadius: 1, backgroundColor: colors.text },
  times: { flexDirection: 'row', justifyContent: 'space-between' },
  mini: { height: 12, justifyContent: 'center' },
  miniTrack: { height: 6, borderRadius: 3, backgroundColor: 'rgba(255,255,255,0.1)' },
  miniSel: { position: 'absolute', height: 10, borderRadius: 3 },
  controls: { flexDirection: 'row', gap: 10 },
  small: { minWidth: 56, minHeight: 42, paddingHorizontal: 8, borderRadius: radius.md, backgroundColor: colors.glass, borderWidth: 1, borderColor: colors.border, alignItems: 'center', justifyContent: 'center' },
  auto: {
    flex: 1,
    minHeight: 42,
    paddingHorizontal: 8,
    borderRadius: radius.md,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    backgroundColor: 'rgba(255,77,141,0.12)',
    borderWidth: 1,
    borderColor: 'rgba(255,77,141,0.4)',
  },
  option: { flexDirection: 'row', alignItems: 'center' },
});
