import { useMemo, useState } from 'react';
import { ScrollView, StyleSheet, TextInput, View } from 'react-native';
import { router } from 'expo-router';
import Animated from 'react-native-reanimated';
import { useTemplates } from '@/api/hooks';
import type { Template } from '@/api/types';
import {
  AppText,
  Chip,
  CollectionBanner,
  type Collection,
  Icon,
  IconButton,
  Screen,
  SectionHeader,
  TAB_BAR_SPACE,
  TemplateGrid,
  TemplateGridSkeleton,
  useTemplateGrid,
} from '@/components';
import { useAutoplayRows } from '@/hooks/useAutoplayRows';
import { useCategoryTiles } from '@/hooks/useCategoryTiles';
import { useT } from '@/i18n';
import { useFontFamily } from '@/i18n/font';
import { colors, enterUp, fonts, screenPadding, stagger } from '@/theme';

export default function Explore() {
  const t = useT();
  const inputFont = useFontFamily(fonts.regular);
  const tiles = useCategoryTiles();
  const [query, setQuery] = useState('');
  const [occasion, setOccasion] = useState<string | undefined>();
  const { data = [], isLoading } = useTemplates({ category: occasion, q: query || undefined });
  // Real numbers from the database (the unfiltered list is cached, Home loads the same one).
  const { data: all = [] } = useTemplates();
  // Featured card: every live category that has templates, one after another (typewriter title).
  const collections = useMemo(
    () =>
      tiles
        .filter((o) => !o.soon)
        .flatMap((o): Collection[] => {
          if (!all.some((x) => (x.category ?? x.occasion) === o.id)) return [];
          return [{ id: o.id, title: t.explore.collectionTitles[o.id] ?? o.label, icon: o.icon, colors: o.colors }];
        }),
    [tiles, all, t],
  );
  const top = data; // the admin's order (same as Home and the Create list)
  const { cardW, cardH, rowHeights } = useTemplateGrid(top.length);
  // The row in the middle of the screen plays its previews silently.
  const autoplay = useAutoplayRows(rowHeights);
  const open = (tpl: Template) => router.push({ pathname: '/create/template/[id]', params: { id: tpl.id } });

  return (
    <Screen glow="violet" bottomInset={TAB_BAR_SPACE} contentStyle={{ gap: 18 }} scrollProps={autoplay.scrollProps}>
      <Animated.View entering={enterUp(stagger(0))} style={styles.header}>
        <AppText variant="h1" style={{ flex: 1 }}>
          {t.explore.title}
        </AppText>
        <IconButton icon="filter" label={t.explore.filters} />
      </Animated.View>

      <Animated.View entering={enterUp(stagger(1))} style={{ paddingHorizontal: screenPadding }}>
        <View style={styles.search}>
          <Icon name="search" size={18} color={colors.faint} />
          <TextInput
            value={query}
            onChangeText={setQuery}
            placeholder={t.explore.searchPlaceholder}
            placeholderTextColor={colors.faint}
            selectionColor={colors.pink}
            style={[styles.searchInput, { fontFamily: inputFont }]}
            accessibilityLabel={t.explore.searchLabel}
            returnKeyType="search"
          />
          <Icon name="mic" size={18} color={colors.textSecondary} />
        </View>
      </Animated.View>

      <Animated.View entering={enterUp(stagger(1))}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.hRow}>
          <Chip label={t.explore.all} selected={!occasion} onPress={() => setOccasion(undefined)} />
          {tiles.filter((o) => !o.soon).map((o) => (
            <Chip key={o.id} label={o.label} selected={occasion === o.id} onPress={() => setOccasion(occasion === o.id ? undefined : o.id)} />
          ))}
        </ScrollView>
      </Animated.View>

      {!query && collections.length > 0 ? (
        <Animated.View entering={enterUp(stagger(2))} style={{ paddingHorizontal: screenPadding }}>
          <CollectionBanner collections={collections} onOpen={setOccasion} />
        </Animated.View>
      ) : null}

      <Animated.View entering={enterUp(stagger(3))} style={{ gap: 12 }} onLayout={autoplay.onSectionLayout}>
        <SectionHeader title={query ? t.explore.resultsFor(query) : t.explore.topThisWeek} />
        {isLoading ? (
          <TemplateGridSkeleton cardW={cardW} cardH={cardH} />
        ) : top.length === 0 ? (
          <AppText variant="bodySm" color="muted" align="center" style={{ marginTop: 16 }}>
            {t.explore.noResults}
          </AppText>
        ) : (
          <TemplateGrid
            templates={top}
            cardW={cardW}
            cardH={cardH}
            onPress={open}
            activeRow={autoplay.activeRow}
            onLayout={autoplay.onGridLayout}
          />
        )}
      </Animated.View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: screenPadding },
  search: {
    height: 48,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.05)',
    borderWidth: 1,
    borderColor: colors.border,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingHorizontal: 14,
  },
  searchInput: { flex: 1, color: colors.text, fontFamily: fonts.regular, fontSize: 14, paddingVertical: 0 },
  hRow: { paddingHorizontal: screenPadding, gap: 8 },
});
