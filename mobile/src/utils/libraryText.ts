import type { LibraryItem } from '@/api/types';
import { occasionLabel } from '@/constants/catalog';
import { getT } from '@/i18n';

/** "For Priya" / "प्रिया के लिए" — built from the item's parts; older servers only send the English `title`. */
export const libraryTitle = (item: LibraryItem) => {
  const t = getT().library;
  if (item.forSelf) return t.forMe;
  if (item.recipientName) return t.forName(item.recipientName);
  return item.title;
};

/** Just the name ("Priya" / "मेरे लिए") for small cards. */
export const libraryShortTitle = (item: LibraryItem) => {
  if (item.forSelf) return getT().library.forMe;
  return item.recipientName ?? item.title.replace(/^For /, '');
};

/** "Birthday · Filmy Gold" / "जन्मदिन · Filmy Gold" (the template name is the admin's). */
export const librarySubtitle = (item: LibraryItem) =>
  item.occasion && item.templateName ? `${occasionLabel(item.occasion)} · ${item.templateName}` : item.subtitle;
