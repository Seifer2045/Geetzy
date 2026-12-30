import { useState } from 'react';
import { StyleSheet, useWindowDimensions, View, type LayoutChangeEvent } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { colors, MAX_CONTENT_W, spacing } from '@/theme';
import { GlowBackground } from './GlowBackground';

/** 0 = roomy (design size) · 1 = tighter · 2 = tightest (short phones, big text). */
export type Density = 0 | 1 | 2;

type Props = {
  /** Picture area: gets the height that is left over. */
  hero: (height: number) => React.ReactNode;
  /** Smallest useful picture height per density; when less is left, the page goes one step tighter. */
  minHero: readonly [number, number, number];
  children: (density: Density) => React.ReactNode;
  footer?: React.ReactNode;
  /** Share of the free height that goes under the content instead of to the picture (0 = none). */
  below?: number;
  glow?: React.ComponentProps<typeof GlowBackground>['variant'] | false;
};

const Fitted = ({ hero, minHero, children, footer, below = 0, glow = 'default' }: Props) => {
  const insets = useSafeAreaInsets();
  const { height, fontScale } = useWindowDimensions();
  const roomy = height / Math.min(Math.max(fontScale, 1), 1.3);
  const [density, setDensity] = useState<Density>(roomy >= 780 ? 0 : roomy >= 690 ? 1 : 2);
  const [page, setPage] = useState(0);
  const [content, setContent] = useState(0);
  const [foot, setFoot] = useState(footer ? 0 : 1);
  const measure = (set: (h: number) => void) => (e: LayoutChangeEvent) => set(e.nativeEvent.layout.height);

  const measured = page > 0 && content > 0 && foot > 0;
  const room = page - (footer ? foot : 0); // for picture + content
  const free = Math.max(0, room - content);
  if (measured && density < 2 && free / (1 + below) < minHero[density]) setDensity((density + 1) as Density);
  // Even the tightest version is too tall (tiny screen + huge font): shrink the content to fit. Never scroll, never cut.
  const top = minHero[2];
  const scale = measured && density === 2 && free < top ? Math.max(0.5, (room - top) / content) : 1;
  const heroHeight = scale < 1 ? top : free / (1 + below);

  return (
    <View style={styles.root}>
      {glow ? <GlowBackground variant={glow} /> : null}
      <View style={[styles.column, { paddingTop: insets.top + spacing.sm }]}>
        <View style={{ flex: 1 }} onLayout={measure(setPage)}>
          <View style={{ height: heroHeight }}>{measured ? hero(heroHeight) : null}</View>
          <View style={scale < 1 ? { height: content * scale } : null}>
            <View onLayout={measure(setContent)} style={{ transform: [{ scale }], transformOrigin: 'top', opacity: measured ? 1 : 0 }}>
              {children(density)}
            </View>
          </View>
          {footer ? (
            <View onLayout={measure(setFoot)} style={styles.footer}>
              {footer}
            </View>
          ) : null}
        </View>
      </View>
    </View>
  );
};

/** A page that always fits the screen without scrolling. It measures itself again when the screen or font size changes. */
export const FitPage = (props: Props) => {
  const { width, height, fontScale } = useWindowDimensions();
  return <Fitted key={`${width}x${height}x${fontScale}`} {...props} />;
};

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg, overflow: 'hidden' },
  column: { flex: 1, width: '100%', maxWidth: MAX_CONTENT_W, alignSelf: 'center' },
  footer: { position: 'absolute', left: 0, right: 0, bottom: 0 },
});
