import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { getT, useT, type Messages } from '@/i18n';
import { colors, radius, spacing, useLayout } from '@/theme';
import { longDate } from '@/utils/format';
import { AppText } from './AppText';
import { BottomSheet } from './BottomSheet';
import { Button } from './Button';
import { Icon, type IconName } from './Icon';
import { GradientFill } from './primitives';
import { PressableScale } from './PressableScale';
import { WheelPicker, type WheelOption } from './WheelPicker';

// Without a year, 29 February is allowed.
const DAYS_IN_MONTH = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
const leap = (y: number) => (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
export const daysIn = (month: number, year?: number | null) =>
  month === 2 && year != null && !leap(year) ? 28 : DAYS_IN_MONTH[month - 1] ?? 31;

const FIRST_YEAR = 1950;
/** Month names follow the app language (t.format.months). */
const monthOptions = (t: Messages): WheelOption<number>[] => t.format.months.map((label, i) => ({ label, value: i + 1 }));
const dayOptions = (month: number, year: number | null): WheelOption<number>[] =>
  Array.from({ length: daysIn(month, year) }, (_, i) => ({ label: String(i + 1), value: i + 1 }));
const yearOptions = (first = FIRST_YEAR): WheelOption<number>[] => {
  const now = new Date().getFullYear();
  return Array.from({ length: now - first + 1 }, (_, i) => ({ label: String(now - i), value: now - i }));
};

/** What the date in the video is: decides every word of the field (set per template in the admin). */
export type DateKind = 'birthday' | 'anniversary' | 'special';

const DATE_ICON: Record<DateKind, IconName> = { birthday: 'cake', anniversary: 'heart', special: 'sparkle' };

/**
 * Wording for the date field (words from `t.details.date`, current app language unless `t` is given).
 * "For me" videos talk about YOUR birthday (anniversary/special already say "your"/"the").
 */
export const dateCopy = (kind: DateKind = 'birthday', forSelf = false, t: Messages = getT()) => {
  const words = forSelf && kind === 'birthday' ? t.details.date.birthdaySelf : t.details.date[kind];
  return { ...words, icon: DATE_ICON[kind] };
};

type Props = {
  day: number | null;
  month: number | null;
  /** Only used with `withYear`. */
  year?: number | null;
  /** The video also shows the year: a third wheel. */
  withYear?: boolean;
  kind?: DateKind;
  /** "For me" video: "Your birthday" instead of "Their birthday". */
  forSelf?: boolean;
  /** Smaller field (details screen). */
  compact?: boolean;
  /** Own wording instead of the video-date words (onboarding: "Date of birth"). */
  copy?: { title: string; placeholder: string; missing: string; icon?: IconName };
  /** Small line under the chosen date in the field (default: "Tap to change"). */
  chosenNote?: string;
  /** Line under the big date in the sheet (default: "Shown in the video…"). */
  sheetNote?: string;
  /** Where the wheels start when nothing is picked yet (default: today). */
  initial?: { day: number; month: number; year: number };
  /** Oldest year on the year wheel (default 1950). */
  firstYear?: number;
  onChange: (day: number, month: number, year: number | null) => void;
};

/**
 * Date field for templates whose video shows a date: a birthday, an anniversary or a special day. Day + month, plus the
 * year when the design shows it. Tap -> sheet with Day | Month (| Year) wheels and a live preview; "Done" saves.
 */
export const BirthdayPicker = ({
  day,
  month,
  year = null,
  withYear = false,
  kind = 'birthday',
  forSelf = false,
  compact = false,
  copy: ownCopy,
  sheetNote,
  chosenNote,
  initial,
  firstYear,
  onChange,
}: Props) => {
  const t = useT();
  const { isShort } = useLayout();
  const copy = ownCopy ? { ...ownCopy, icon: ownCopy.icon ?? 'cake' } : dateCopy(kind, forSelf, t);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<{ day: number; month: number; year: number | null }>({ day: 1, month: 1, year: null });
  const complete = day != null && month != null && (!withYear || year != null);
  const chosen = complete ? longDate(day, month, withYear ? year : null) : null;

  const openSheet = () => {
    const now = new Date();
    const start = initial ?? { day: now.getDate(), month: now.getMonth() + 1, year: now.getFullYear() };
    setDraft({ day: day ?? start.day, month: month ?? start.month, year: withYear ? year ?? start.year : null });
    setOpen(true);
  };
  const pickMonth = (m: number) => setDraft((d) => ({ ...d, month: m, day: Math.min(d.day, daysIn(m, d.year)) }));
  const pickYear = (y: number) => setDraft((d) => ({ ...d, year: y, day: Math.min(d.day, daysIn(d.month, y)) }));
  const done = () => {
    onChange(draft.day, draft.month, withYear ? draft.year : null);
    setOpen(false);
  };

  return (
    <>
      <PressableScale
        onPress={openSheet}
        style={[styles.field, compact && styles.fieldCompact, open && styles.focused]}
        accessibilityRole="button"
        accessibilityLabel={chosen ? t.details.dateChosenA11y(copy.title, chosen) : copy.missing}
      >
        <GradientFill style={[styles.iconBox, compact && styles.iconBoxCompact, { flexShrink: 0 }]}>
          <Icon name={copy.icon} size={compact ? 16 : 20} strokeWidth={2} />
        </GradientFill>
        <View style={{ flex: 1, gap: 2 }}>
          <AppText variant={chosen && !compact ? 'h3' : 'title'} color={chosen ? 'text' : 'faint'} numberOfLines={1}>
            {chosen ?? copy.placeholder}
          </AppText>
          <AppText variant="caption" color="muted">
            {chosen ? chosenNote ?? t.details.tapToChange : withYear ? t.details.dayMonthYear : t.details.dayMonthNoYear}
          </AppText>
        </View>
        <Icon name="chevronRight" size={18} color={colors.muted} />
      </PressableScale>

      <BottomSheet visible={open} onClose={() => setOpen(false)} title={copy.title} maxHeightRatio={0.85}>
        <View style={styles.sheetBody}>
          <View style={styles.preview}>
            <AppText variant={isShort ? 'h2' : 'display'} align="center" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}>
              {longDate(draft.day, draft.month, draft.year)}
            </AppText>
            <AppText variant="caption" color="muted" align="center">
              {sheetNote ?? t.details.shownInVideo}
            </AppText>
          </View>
          <View style={styles.wheels}>
            <View style={{ flex: 1, gap: spacing.sm }}>
              <AppText variant="overline" color="muted" align="center">
                {t.details.day}
              </AppText>
              <WheelPicker label={t.details.day} options={dayOptions(draft.month, draft.year)} value={draft.day} onChange={(d) => setDraft((s) => ({ ...s, day: d }))} />
            </View>
            <View style={{ flex: 2.4, gap: spacing.sm }}>
              <AppText variant="overline" color="muted" align="center">
                {t.details.month}
              </AppText>
              <WheelPicker label={t.details.month} options={monthOptions(t)} value={draft.month} onChange={pickMonth} />
            </View>
            {withYear && draft.year != null ? (
              <View style={{ flex: 1.3, gap: spacing.sm }}>
                <AppText variant="overline" color="muted" align="center">
                  {t.details.year}
                </AppText>
                <WheelPicker label={t.details.year} options={yearOptions(firstYear)} value={draft.year} onChange={pickYear} />
              </View>
            ) : null}
          </View>
          <Button label={t.common.done} onPress={done} />
        </View>
      </BottomSheet>
    </>
  );
};

const styles = StyleSheet.create({
  field: {
    minHeight: 68,
    borderRadius: radius.lg,
    backgroundColor: 'rgba(255,255,255,0.05)',
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
  },
  fieldCompact: { minHeight: 56, paddingVertical: spacing.sm, borderRadius: radius.md, gap: spacing.sm + 2 },
  iconBoxCompact: { width: 36, height: 36, borderRadius: radius.sm + 2 },
  focused: { borderColor: 'rgba(255,77,141,0.6)', backgroundColor: 'rgba(255,77,141,0.06)' },
  iconBox: { width: 44, height: 44, borderRadius: radius.md, alignItems: 'center', justifyContent: 'center' },
  sheetBody: { gap: spacing.xl, paddingTop: spacing.xs },
  preview: { gap: spacing.xs },
  wheels: { flexDirection: 'row', gap: spacing.md },
});
