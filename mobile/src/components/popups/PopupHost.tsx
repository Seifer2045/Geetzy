import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { router, useIsFocused, type Href } from 'expo-router';
import { useQueryClient } from '@tanstack/react-query';
import { billingKey } from '@/api/hooks';
import { useReducedMotion } from 'react-native-reanimated';
import { create } from 'zustand';
import { api } from '@/api/client';
import type { Popup } from '@/api/types';
import { appVersion } from '@/notifications/push';
import { colors, motion } from '@/theme';
import { InfoPopup } from './InfoPopup';
import { PopupShell } from './PopupShell';
import { ScratchPopup } from './ScratchPopup';
import { UpdatePopup } from './UpdatePopup';

type PopupStore = {
  queue: Popup[];
  /** True once the first check has finished (the push prompt waits for it, so two sheets never stack). */
  checked: boolean;
  set: (queue: Popup[]) => void;
  shift: () => void;
};

export const usePopupStore = create<PopupStore>((set) => ({
  queue: [],
  checked: false,
  set: (queue) => set({ queue, checked: true }),
  shift: () => set((s) => ({ queue: s.queue.slice(1) })),
}));

/** Nothing on screen and the first check is done (other sheets may open now). */
export const usePopupsIdle = () => usePopupStore((s) => s.checked && s.queue.length === 0);

const RECHECK_MS = 5 * 60_000;

/**
 * Admin pop-ups (scratch card, update the app, notice), one at a time. Mounted in the tabs layout, so they never interrupt
 * the create flow. Checks on start and when the app comes back to the front (at most every 5 minutes).
 */
export const PopupHost = () => {
  const qc = useQueryClient();
  const current = usePopupStore((s) => s.queue[0]);
  const { set, shift } = usePopupStore.getState();
  const [shown, setShown] = useState(false);
  const closing = useRef(false);
  const lastCheck = useRef(0);
  const seen = useRef(new Set<string>());
  const reduceMotion = useReducedMotion();
  // The tabs stay mounted under the create flow and the paywall: wait there, so nothing covers a payment result.
  const onTabs = useIsFocused();

  const check = useCallback(async (force = false) => {
    if (!force && Date.now() - lastCheck.current < RECHECK_MS) return;
    lastCheck.current = Date.now();
    try {
      const list = await api.listPopups(appVersion());
      // Keep the one on screen first (a re-check must not swap it away mid-scratch).
      const now = usePopupStore.getState().queue[0];
      set(now ? [now, ...list.filter((p) => p.id !== now.id)] : list);
    } catch {
      usePopupStore.setState({ checked: true }); // offline: try again next time
    }
  }, [set]);

  useEffect(() => {
    const first = setTimeout(() => void check(true), 1200); // after the home screen has drawn
    const sub = AppState.addEventListener('change', (s) => {
      if (s === 'active') void check();
    });
    return () => {
      clearTimeout(first);
      sub.remove();
    };
  }, [check]);

  useEffect(() => {
    if (!current || !onTabs) return;
    closing.current = false;
    setShown(true);
    if (!seen.current.has(current.id)) {
      seen.current.add(current.id);
      void api.popupSeen(current.id).catch(() => undefined);
    }
  }, [current?.id, onTabs]);

  const close = (after?: () => void) => {
    if (!current || closing.current) return;
    closing.current = true;
    if (!current.force) void api.closePopup(current.id).catch(() => undefined);
    setShown(false);
    setTimeout(() => {
      shift();
      after?.();
    }, reduceMotion ? 0 : motion.exitMs);
  };

  const go = (route: string | null) => () => {
    if (route && route.startsWith('/')) router.push(route as Href);
  };

  if (!current || !onTabs) return null;

  const onClose = current.force ? undefined : () => close();
  const glow = current.type === 'scratch' ? colors.pink : current.type === 'update' ? colors.violet : colors.magenta;

  return (
    <PopupShell shown={shown} onClose={onClose} glow={glow} accessibilityLabel={current.title}>
      {current.type === 'scratch' ? (
        <ScratchPopup
          key={current.id}
          popup={current}
          scratch={async () => {
            const res = await api.scratch(current.id);
            void qc.invalidateQueries({ queryKey: ['rewards'] });
            void qc.invalidateQueries({ queryKey: billingKey }); // a won video is 50 credits
            return res;
          }}
          onUse={() => close(go(current.ctaRoute || '/create/templates'))}
          onDone={() => close()}
        />
      ) : current.type === 'update' ? (
        <UpdatePopup popup={current} />
      ) : (
        <InfoPopup popup={current} onCta={() => close(go(current.ctaRoute))} />
      )}
    </PopupShell>
  );
};
