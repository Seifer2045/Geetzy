import { useEffect, useRef, useState } from 'react';
import type { Gift, GiftStatus } from '@/api/types';
import { env } from '@/config/env';

/**
 * Smooth progress for the "making your video" screen.
 *
 * The server only reports checkpoints (queued 5%, composing 45%, rendering 75%, ready 100%) and the long
 * Shotstack render sits on one of them, so the raw number jumps and then stalls. Here each stage owns a band
 * of the bar and moves through it on a time estimate (fast at first, then slower, never reaching the band end
 * on its own). A new stage starts its band, the shown value glides to it (no jumps), never goes backwards,
 * and only reaches 100% when the server says the video is ready.
 */
type Stage = 'start' | 'song' | 'render' | 'ready' | 'failed';
type Band = { from: number; to: number; sec: number };

const LIVE = !env.useMock;
/** `sec` = typical time of the stage (mock: the 14 s fake job). */
const BANDS: Record<'start' | 'song' | 'render', Band> = {
  start: { from: 0, to: 0.1, sec: LIVE ? 5 : 1.1 },
  song: { from: 0.1, to: 0.3, sec: LIVE ? 10 : 7.3 },
  render: { from: 0.3, to: 0.97, sec: LIVE ? 60 : 5.6 },
};
const ORDER = ['start', 'song', 'render'] as const;

const stageOf = (s: GiftStatus): Stage =>
  s === 'queued' ? 'start' : s === 'writing_lyrics' || s === 'composing' ? 'song' : s === 'rendering' ? 'render' : s === 'failed' ? 'failed' : 'ready';

/** Where the bar should be after `t` seconds in a stage: ~89% of the band at the typical time, then a slow crawl. */
const estimate = (b: Band, t: number) => b.from + (b.to - b.from) * (1 - Math.exp((-2.2 * t) / b.sec));

const secondsLeft = (stage: keyof typeof BANDS, t: number) => {
  const i = ORDER.indexOf(stage);
  const here = Math.max(BANDS[stage].sec - t, BANDS[stage].sec * 0.1);
  return ORDER.slice(i + 1).reduce((sum, k) => sum + BANDS[k].sec, here);
};

export type MakingProgress = {
  /** 0..1, smooth and never going backwards. */
  progress: number;
  /** Rough seconds left (0 when ready). */
  remainingSec: number;
  /** The video is ready AND the bar has reached 100%: time to move on. */
  finished: boolean;
};

export function useMakingProgress(gift: Gift | undefined): MakingProgress {
  const latest = useRef(gift);
  latest.current = gift;
  const since = useRef<{ stage: Stage; at: number } | null>(null);
  const shown = useRef(0);
  const [state, setState] = useState<MakingProgress>({ progress: 0, remainingSec: secondsLeft('start', 0), finished: false });

  useEffect(() => {
    let last = Date.now();
    const tick = () => {
      const g = latest.current;
      if (!g) return;
      const now = Date.now();
      const dt = Math.min(0.5, (now - last) / 1000);
      last = now;
      const stage = stageOf(g.status);
      if (stage === 'failed') return;

      if (since.current?.stage !== stage) {
        let at = now;
        // Opened in the middle of a job (e.g. from the Library): start the stage where it probably is.
        if (!since.current && stage !== 'ready') {
          const elapsed = Math.max(0, (now - Date.parse(g.createdAt)) / 1000);
          const before = ORDER.slice(0, ORDER.indexOf(stage)).reduce((sum, k) => sum + BANDS[k].sec, 0);
          at -= Math.min(Math.max(0, elapsed - before), BANDS[stage].sec * 1.5) * 1000;
        }
        // Opened when it is already done: no need to play the whole bar.
        if (!since.current && stage === 'ready') shown.current = 1;
        since.current = { stage, at };
      }

      const t = (now - since.current.at) / 1000;
      const target = stage === 'ready' ? 1 : estimate(BANDS[stage], t);
      const cur = shown.current;
      // Glide towards the target (a new stage never jumps); ready glides faster.
      let next = cur + (Math.max(target, cur) - cur) * Math.min(1, dt * (stage === 'ready' ? 4.5 : 2.5));
      if (stage === 'ready' && next > 0.995) next = 1;
      shown.current = next;

      const remainingSec = stage === 'ready' ? 0 : secondsLeft(stage, t);
      const finished = stage === 'ready' && next === 1;
      setState((s) =>
        Math.abs(s.progress - next) < 0.0005 && s.finished === finished && Math.round(s.remainingSec) === Math.round(remainingSec)
          ? s
          : { progress: next, remainingSec, finished },
      );
    };
    tick();
    const id = setInterval(tick, 100);
    return () => clearInterval(id);
  }, []);

  return state;
}
