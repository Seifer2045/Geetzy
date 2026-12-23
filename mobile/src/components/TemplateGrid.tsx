import { StyleSheet, useWindowDimensions, View } from 'react-native';
import Animated from 'react-native-reanimated';
import type { Template } from '@/api/types';
import { enterUp, gridColumns, MAX_WIDE_W, screenPadding } from '@/theme';
import { TEMPLATE_ASPECT, TemplateCard } from './TemplateCard';

export const GRID_GAP = 12;

/**
 * Card size for a grid across the content column (Home, Explore, Templates): 2 columns on phones, 3–4 on tablets and
 * open foldables. `maxWidth` = the Screen's `maxWidth` (the column is centred on wide screens).
 */
export function useTemplateGrid(maxWidth = MAX_WIDE_W) {
  const { width } = useWindowDimensions();
  const inner = Math.min(width, maxWidth) - screenPadding * 2;
  const columns = gridColumns(inner, GRID_GAP);
  const cardW = Math.floor((inner - GRID_GAP * (columns - 1)) / columns);
  const cardH = Math.round(cardW * TEMPLATE_ASPECT);
  return { cardW, cardH, columns };
}

type Props = {
  templates: Template[];
  cardW: number;
  cardH: number;
  onPress: (t: Template) => void;
};

/** Template cards in rows (2 columns on phones) in the given order. Previews play only on a long-press (TemplateCard). */
export function TemplateGrid({ templates, cardW, cardH, onPress }: Props) {
  return (
    <View style={styles.grid}>
      {templates.map((t, i) => (
        <Animated.View key={t.id} entering={enterUp(i * 60)}>
          <TemplateCard template={t} width={cardW} height={cardH} onPress={onPress} />
        </Animated.View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: GRID_GAP, rowGap: GRID_GAP, paddingHorizontal: screenPadding },
});
