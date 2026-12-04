import LottieView from 'lottie-react-native';
import type { StyleProp, ViewStyle } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';

// Drop LottieFiles exports into assets/lottie with the same names to upgrade the art.
const SOURCES = {
  confetti: require('../../assets/lottie/confetti-burst.json'),
  equalizer: require('../../assets/lottie/equalizer.json'),
  notes: require('../../assets/lottie/music-notes.json'),
  loader: require('../../assets/lottie/photo-loader.json'),
  /** Rings + sparkles bursting out once (HD video ready). */
  success: require('../../assets/lottie/success-burst.json'),
  /** Slow twinkles around a 9:16 card, loops. */
  halo: require('../../assets/lottie/sparkle-halo.json'),
  /** A bell swings and a dot pops (Notifications empty state), loops. */
  bell: require('../../assets/lottie/bell-ring.json'),
  /** Notes, hearts and sparkles rising slowly (onboarding background), 8 s seamless loop. Made by scripts/lottie-onboarding.cjs. */
  onboarding: require('../../assets/lottie/onboarding-bg.json'),
} as const;

export type LottieName = keyof typeof SOURCES;

type Props = {
  name: LottieName;
  loop?: boolean;
  style?: StyleProp<ViewStyle>;
  speed?: number;
  onFinish?: () => void;
  /** 'cover' for full-screen backgrounds (fills the screen, crops the sides). */
  resizeMode?: 'contain' | 'cover';
};

export const Lottie = ({ name, loop = true, style, speed = 1, onFinish, resizeMode = 'contain' }: Props) => {
  const reduceMotion = useReducedMotion();
  return (
    <LottieView
      source={SOURCES[name]}
      autoPlay={!reduceMotion}
      loop={loop && !reduceMotion}
      speed={speed}
      style={style}
      resizeMode={resizeMode}
      onAnimationFinish={onFinish}
    />
  );
};
