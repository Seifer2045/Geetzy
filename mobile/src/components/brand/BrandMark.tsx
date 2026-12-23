import { useId } from 'react';
import Svg, { Defs, LinearGradient, Path, RadialGradient, Rect, Stop } from 'react-native-svg';
import { G, markColors, markFrame, type MarkVariant } from './geometry';

type Props = {
  /** Width and height in px. */
  size?: number;
  variant?: MarkVariant;
  /** Draw the app-icon tile (plum gradient + glow) behind the mark. */
  tile?: boolean;
  /** The gold spark; hidden automatically when the mark is too small to show it. */
  spark?: boolean;
};

/** Ring gradient (or a flat colour) for the G. Ids must be unique per instance (several marks on one screen). */
export const RingPaint = ({ id }: { id: string }) => (
  <LinearGradient id={id} x1={G.gradient.x1} y1={G.gradient.y1} x2={G.gradient.x2} y2={G.gradient.y2} gradientUnits="userSpaceOnUse">
    <Stop offset="0" stopColor={G.gradient.stops[0]} />
    <Stop offset="0.5" stopColor={G.gradient.stops[1]} />
    <Stop offset="1" stopColor={G.gradient.stops[2]} />
  </LinearGradient>
);

/** The app-icon tile: plum gradient with a soft glow behind the G. */
export const TileBackground = ({ id }: { id: string }) => (
  <>
    <Defs>
      <LinearGradient id={`${id}-bg`} x1="256" y1="0" x2="256" y2="512" gradientUnits="userSpaceOnUse">
        <Stop offset="0" stopColor={G.tile.top} />
        <Stop offset="1" stopColor={G.tile.bottom} />
      </LinearGradient>
      <RadialGradient id={`${id}-halo`} cx="256" cy="262" r="230" gradientUnits="userSpaceOnUse">
        <Stop offset="0" stopColor={G.tile.halo} stopOpacity={0.34} />
        <Stop offset="0.6" stopColor={G.tile.haloEdge} stopOpacity={0.1} />
        <Stop offset="1" stopColor={G.tile.haloEdge} stopOpacity={0} />
      </RadialGradient>
    </Defs>
    <Rect width="512" height="512" rx={G.tile.radius} fill={`url(#${id}-bg)`} />
    <Rect width="512" height="512" rx={G.tile.radius} fill={`url(#${id}-halo)`} />
  </>
);

/** The Geetzy logo mark ("G Wave"): a gradient G whose bar turns into sound bars, with a gold spark. */
export const BrandMark = ({ size = 48, variant = 'color', tile = false, spark = true }: Props) => {
  const id = `g${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const c = markColors(variant);
  const f = markFrame(tile);
  // Below ~28 px the spark is a smudge: drop it (the construction sheet says it "fades away at small sizes").
  const showSpark = spark && size >= 28;
  return (
    <Svg width={size} height={size} viewBox={`${f.x} ${f.y} ${f.size} ${f.size}`}>
      {c.ring === null ? (
        <Defs>
          <RingPaint id={`${id}-ring`} />
        </Defs>
      ) : null}
      {tile ? <TileBackground id={id} /> : null}
      <Path
        d={G.ringPath}
        fill="none"
        stroke={c.ring ?? `url(#${id}-ring)`}
        strokeWidth={G.weight}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {G.bars.map((b) => (
        <Rect key={b.x} x={b.x} y={G.centre - b.h / 2} width={G.barWidth} height={b.h} rx={G.barWidth / 2} fill={c.bars} />
      ))}
      {showSpark ? <Path d={G.sparkPath} fill={c.spark} /> : null}
    </Svg>
  );
};
