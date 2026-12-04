import {
  Easing,
  ReduceMotion,
  withDelay,
  withTiming,
  type EntryExitAnimationFunction,
  type SharedValue,
} from 'react-native-reanimated';
import { motion } from './tokens';

/** Enter: opacity 0→1 + translateY 12→0, 300ms ease-out, optional delay (stagger). */
export const enterUp = (delay = 0): EntryExitAnimationFunction => () => {
  'worklet';
  const cfg = { duration: motion.enterMs, easing: Easing.out(Easing.quad) };
  return {
    initialValues: { opacity: 0, transform: [{ translateY: motion.enterOffset }] },
    animations: {
      opacity: withDelay(delay, withTiming(1, cfg)),
      transform: [{ translateY: withDelay(delay, withTiming(0, cfg)) }],
    },
  };
};

/** Exit: softer than enter — 150ms, fixed -12px. */
export const exitUp: EntryExitAnimationFunction = () => {
  'worklet';
  const cfg = { duration: motion.exitMs, easing: Easing.in(Easing.quad) };
  return {
    initialValues: { opacity: 1, transform: [{ translateY: 0 }] },
    animations: {
      opacity: withTiming(0, cfg),
      transform: [{ translateY: withTiming(-motion.enterOffset, cfg) }],
    },
  };
};

/** Exit downwards (sheets and dialogs go back where they came from): 150ms, +12px. */
export const exitDown: EntryExitAnimationFunction = () => {
  'worklet';
  const cfg = { duration: motion.exitMs, easing: Easing.in(Easing.quad) };
  return {
    initialValues: { opacity: 1, transform: [{ translateY: 0 }] },
    animations: {
      opacity: withTiming(0, cfg),
      transform: [{ translateY: withTiming(motion.enterOffset, cfg) }],
    },
  };
};

/**
 * Sideways step change with depth: the old card shrinks back (zooms away) and fades while it slides off,
 * the new card comes in from the screen edge small and grows to full size in the centre.
 * Both run together for `motion.slideMs` on one soft curve (fast start, long gentle settle, no overshoot),
 * so they read as one movement. `dir` = +1 forward (in from the right), -1 back (in from the left).
 * The worklets read `dir.value` when they run, so the leaving card always follows the latest direction.
 * Reduce Motion = a short cross-fade, no movement or zoom.
 */
const SLIDE_DEPTH = 0.86;
/** Share of the screen width the old card travels: a little less than the new one, so it seems to sink back. */
const SLIDE_OUT_TRAVEL = 0.8;

export const slideInX =
  (dir: SharedValue<number>, width: number, reduce = false): EntryExitAnimationFunction =>
  () => {
    'worklet';
    if (reduce) {
      return {
        initialValues: { opacity: 0 },
        animations: { opacity: withTiming(1, { duration: motion.exitMs, reduceMotion: ReduceMotion.Never }) },
      };
    }
    const cfg = { duration: motion.slideMs, easing: Easing.bezier(0.32, 0.72, 0, 1) };
    return {
      initialValues: { opacity: 0.3, transform: [{ translateX: dir.value * width }, { scale: SLIDE_DEPTH }] },
      animations: {
        opacity: withTiming(1, cfg),
        transform: [{ translateX: withTiming(0, cfg) }, { scale: withTiming(1, cfg) }],
      },
    };
  };

export const slideOutX =
  (dir: SharedValue<number>, width: number, reduce = false): EntryExitAnimationFunction =>
  () => {
    'worklet';
    if (reduce) {
      return {
        initialValues: { opacity: 1 },
        animations: { opacity: withTiming(0, { duration: motion.exitMs, reduceMotion: ReduceMotion.Never }) },
      };
    }
    const cfg = { duration: motion.slideMs, easing: Easing.bezier(0.32, 0.72, 0, 1) };
    return {
      initialValues: { opacity: 1, transform: [{ translateX: 0 }, { scale: 1 }] },
      animations: {
        opacity: withTiming(0, cfg),
        transform: [{ translateX: withTiming(-dir.value * width * SLIDE_OUT_TRAVEL, cfg) }, { scale: withTiming(SLIDE_DEPTH, cfg) }],
      },
    };
  };

/** Stagger helper: delay for the n-th group. */
export const stagger = (index: number, step: number = motion.staggerMs) => index * step;
