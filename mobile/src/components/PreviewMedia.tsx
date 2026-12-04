import { memo, useEffect } from 'react';
import { StyleSheet } from 'react-native';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { VideoView } from 'expo-video';
import { useSafeVideoPlayer } from '@/hooks/useSafeVideoPlayer';
import Animated, { useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import { motion } from '@/theme';

type Props = {
  /** Gradient shown until the poster has loaded (and when there is none). */
  colors: readonly [string, string];
  posterUri?: string | null;
  /** MP4 that plays muted + looped while `playing` is true. Only real http(s) files play (mock data has none). */
  videoUri?: string | null;
  playing?: boolean;
};

const isRemote = (uri?: string | null): uri is string => !!uri && /^https?:\/\//.test(uri);

/** Muted looping preview. The poster stays visible until the first frame is drawn, then the video fades in over it. */
const AutoVideo = ({ uri }: { uri: string }) => {
  const opacity = useSharedValue(0);
  const fade = useAnimatedStyle(() => ({ opacity: opacity.value }));
  const player = useSafeVideoPlayer(uri, (p) => {
    p.muted = true;
    p.loop = true;
    p.audioMixingMode = 'mixWithOthers'; // never stops the user's music
    p.play();
  });
  useEffect(() => () => {
    opacity.value = 0;
  }, [opacity]);
  return (
    <Animated.View style={[StyleSheet.absoluteFill, fade]} pointerEvents="none">
      <VideoView
        player={player}
        style={StyleSheet.absoluteFill}
        contentFit="cover"
        nativeControls={false}
        // textureView clips to the card's rounded corners on Android (a SurfaceView draws over them)
        surfaceType="textureView"
        useExoShutter={false}
        onFirstFrameRender={() => {
          opacity.value = withTiming(1, { duration: motion.enterMs });
        }}
      />
    </Animated.View>
  );
};

/**
 * Cache key without the query string: a signed link (Library posters) gets a new token on every refresh, which made
 * expo-image download the same picture again each time. The file path itself never changes for the same picture.
 */
const stableKey = (uri: string) => uri.split('?')[0];

/**
 * Card media: gradient → poster picture → (optional) the real preview playing silently. Fills its parent, which should
 * clip (`overflow: 'hidden'`) and give the size.
 */
export const PreviewMedia = memo(({ colors, posterUri, videoUri, playing = false }: Props) => (
  <>
    <LinearGradient colors={colors} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={StyleSheet.absoluteFill} />
    {posterUri ? (
      <Image
        source={{ uri: posterUri, cacheKey: stableKey(posterUri) }}
        style={StyleSheet.absoluteFill}
        contentFit="cover"
        transition={motion.enterMs}
        cachePolicy="memory-disk"
        recyclingKey={stableKey(posterUri)}
        accessibilityIgnoresInvertColors
      />
    ) : null}
    {playing && isRemote(videoUri) ? <AutoVideo key={videoUri} uri={videoUri} /> : null}
  </>
));
PreviewMedia.displayName = 'PreviewMedia';
