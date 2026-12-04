import { useMemo } from 'react';
import { useCategories } from '@/api/hooks';
import type { IconName } from '@/components/Icon';
import { categoryIcon, categoryName, OCCASIONS } from '@/constants/catalog';
import { useAppLanguage } from '@/i18n';

export type CategoryTile = {
  /** Category slug. Same as the old occasion id for Birthday / Anniversary / Couple (slug apology) / Festival. */
  id: string;
  label: string;
  icon: IconName;
  colors: readonly [string, string];
  soon?: boolean;
};

/**
 * Chips / tiles for Home, Explore and Templates. Comes from the server so the admin can add, hide and
 * reorder categories without an app update. Until it loads (or when offline) the built-in list is shown.
 */
export const useCategoryTiles = (): CategoryTile[] => {
  const { data } = useCategories();
  const lang = useAppLanguage(); // labels are read when the list is built: rebuild it when the language changes
  return useMemo(
    () =>
      data && data.length > 0
        ? data.map((c) => ({ id: c.slug, label: categoryName(c.slug, c.name), icon: categoryIcon(c.slug, c.emoji), colors: c.colors }))
        : OCCASIONS.map((o) => ({ ...o })),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [data, lang],
  );
};
