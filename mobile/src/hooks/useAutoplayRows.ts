import { useCallback, useEffect, useRef, useState } from 'react';
import { useWindowDimensions, type LayoutChangeEvent, type NativeScrollEvent, type NativeSyntheticEvent } from 'react-native';
import { useIsFocused } from 'expo-router';
import { useReducedMotion } from 'react-native-reanimated';

/** A row must stay in the middle this long before it starts playing, so fast scrolling does not start/stop players. */
const SETTLE_MS = 250;

/**
 * Which grid row plays its previews: the row nearest the middle of the screen (only one row, so at most two videos decode
 * at once). Nothing plays when the tab is not focused, when no row is on screen, or with Reduce Motion on.
 *
 * Wire it up: `scrollProps` on the Screen, `onSectionLayout` on the section that is a DIRECT child of the Screen content,
 * `onGridLayout` on the grid inside that section. `rowHeights` = height of each row including the gap under it.
 */
export const useAutoplayRows = (rowHeights: number[]) => {
  const focused = useIsFocused();
  const reduceMotion = useReducedMotion();
  const { height: screenH } = useWindowDimensions();
  const sectionY = useRef(0);
  const gridY = useRef(0);
  const scrollY = useRef(0);
  const rowsRef = useRef(rowHeights);
  rowsRef.current = rowHeights;
  const [row, setRow] = useState(-1);
  const settle = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => {
    if (settle.current) clearTimeout(settle.current);
  }, []);

  const update = useCallback(() => {
    const viewTop = scrollY.current;
    const middle = viewTop + screenH * 0.5;
    let top = sectionY.current + gridY.current;
    let best = -1;
    let bestDistance = Infinity;
    rowsRef.current.forEach((h, i) => {
      const center = top + h / 2;
      // the row's centre must be well inside the screen (not hidden under the header or the tab bar)
      if (center > viewTop + screenH * 0.12 && center < viewTop + screenH * 0.82) {
        const d = Math.abs(center - middle);
        if (d < bestDistance) {
          bestDistance = d;
          best = i;
        }
      }
      top += h;
    });
    if (settle.current) clearTimeout(settle.current);
    settle.current = setTimeout(() => {
      settle.current = null;
      setRow((r) => (r === best ? r : best));
    }, SETTLE_MS);
  }, [screenH]);

  const rowsKey = rowHeights.join(',');
  useEffect(update, [rowsKey, update]);

  const onScroll = useCallback(
    (e: NativeSyntheticEvent<NativeScrollEvent>) => {
      scrollY.current = e.nativeEvent.contentOffset.y;
      update();
    },
    [update],
  );
  const onSectionLayout = useCallback(
    (e: LayoutChangeEvent) => {
      sectionY.current = e.nativeEvent.layout.y;
      update();
    },
    [update],
  );
  const onGridLayout = useCallback(
    (e: LayoutChangeEvent) => {
      gridY.current = e.nativeEvent.layout.y;
      update();
    },
    [update],
  );

  return {
    activeRow: focused && !reduceMotion ? row : -1,
    scrollProps: { onScroll, scrollEventThrottle: 100 },
    onSectionLayout,
    onGridLayout,
  };
};
