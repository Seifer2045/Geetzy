import LottieView from 'lottie-react-native';
import type { StyleProp, ViewStyle } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';

// Drop LottieFiles exports into assets/lottie with the same names to upgrade the art.
const SOURCES = {
  confetti: require('../../assets/lottie/confetti-burst.json'),
  notes: require('../../assets/lottie/music-notes.json'),
  /** Rings + sparkles bursting out once (HD video ready). */
  success: require('../../assets/lottie/success-burst.json'),
  /** Slow twinkles around a 9:16 card, loops. */
  halo: require('../../assets/lottie/sparkle-halo.json'),
  /** A bell swings and a dot pops (Notifications empty state), loops. */
  bell: require('../../assets/lottie/bell-ring.json'),
  /** Notes, hearts and sparkles rising slowly (onboarding background), 8 s seamless loop. Made by scripts/lottie-onboarding.cjs. */
  onboarding: require('../../assets/lottie/onboarding-bg.json'),
  /** A payment card gets a red cross and shakes once. Plays once. Made by scripts/lottie-payment.cjs. */
  paymentFailed: require('../../assets/lottie/payment-failed.json'),
} as const;

/** These end on the finished picture: Reduce Motion shows that last frame (their first frame is empty). */
const ENDS_COMPLETE: readonly string[] = ['paymentFailed'];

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
      {...(reduceMotion && ENDS_COMPLETE.includes(name) ? { progress: 1 } : null)}
      loop={loop && !reduceMotion}
      speed={speed}
      style={style}
      resizeMode={resizeMode}
      onAnimationFinish={onFinish}
    />
  );
};
