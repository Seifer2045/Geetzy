import { useMemo } from 'react';
import { StyleSheet, useWindowDimensions, View, type LayoutChangeEvent } from 'react-native';
import Animated from 'react-native-reanimated';
import type { Template } from '@/api/types';
import { useT } from '@/i18n';
import { colors, enterUp, radius, screenPadding } from '@/theme';
import { TEMPLATE_ASPECT, TEMPLATE_CARD_INFO_H, TemplateCard } from './TemplateCard';

export const GRID_GAP = 12;

/** Card size for a 2-column grid across the screen (Home, Explore), and the row heights useAutoplayRows needs. */
export function useTemplateGrid(count: number) {
  const { width } = useWindowDimensions();
  const cardW = (width - screenPadding * 2 - GRID_GAP) / 2;
  const cardH = Math.round(cardW * TEMPLATE_ASPECT);
  const rowHeights = useMemo(
    () => Array.from({ length: Math.ceil(count / 2) }, () => cardH + TEMPLATE_CARD_INFO_H + GRID_GAP),
    [count, cardH],
  );
  return { cardW, cardH, rowHeights };
}

type Props = {
  templates: Template[];
  cardW: number;
  cardH: number;
  onPress: (t: Template) => void;
  /** The grid row whose previews play (useAutoplayRows().activeRow). */
  activeRow?: number;
  /** useAutoplayRows().onGridLayout */
  onLayout?: (e: LayoutChangeEvent) => void;
};

/** Two columns of template cards in the given order. */
export function TemplateGrid({ templates, cardW, cardH, onPress, activeRow = -1, onLayout }: Props) {
  return (
    <View style={styles.grid} onLayout={onLayout}>
      {templates.map((t, i) => (
        <Animated.View key={t.id} entering={enterUp(i * 60)}>
          <TemplateCard template={t} width={cardW} height={cardH} onPress={onPress} playing={activeRow === Math.floor(i / 2)} />
        </Animated.View>
      ))}
    </View>
  );
}

/** Placeholder cards while the grid loads. */
export function TemplateGridSkeleton({ cardW, cardH, count = 4 }: { cardW: number; cardH: number; count?: number }) {
  const t = useT();
  return (
    <View style={styles.grid} accessibilityLabel={t.components.templateGrid.loading}>
      {Array.from({ length: count }, (_, i) => (
        <View key={i} style={{ width: cardW }}>
          <View style={[styles.ghost, { height: cardH }]} />
          <View style={[styles.ghostLine, { width: cardW * 0.7 }]} />
          <View style={[styles.ghostLine, { width: cardW * 0.45, opacity: 0.6 }]} />
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: GRID_GAP, rowGap: GRID_GAP, paddingHorizontal: screenPadding },
  ghost: { borderRadius: radius.xl, backgroundColor: colors.glassSoft, borderWidth: 1, borderColor: colors.border },
  ghostLine: { height: 10, borderRadius: 5, backgroundColor: colors.glassSoft, marginTop: 10 },
});
