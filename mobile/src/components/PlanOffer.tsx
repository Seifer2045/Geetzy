import { StyleSheet, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import type { Billing } from '@/api/types';
import { videosFor } from '@/billing/texts';
import { useT } from '@/i18n';
import { colors, fonts, FONT_CAP_TIGHT, radius, spacing } from '@/theme';
import { dayMonth } from '@/utils/format';
import { AppText } from './AppText';
import type { Density } from './FitPage';
import { Icon, type IconName } from './Icon';

/** The day the next automatic payment is taken if the user pays now. */
export const firstCharge = (prices: Billing['prices'], trial: boolean) => {
  const d = new Date();
  if (trial) d.setDate(d.getDate() + prices.trialDays);
  else d.setMonth(d.getMonth() + 1);
  return dayMonth(d.toISOString());
};

type RowProps = { icon: IconName; color: string; tint: string; title: string; body: string; amount?: string; last?: boolean; gap: number };

const TimelineRow = ({ icon, color, tint, title, body, amount, last, gap }: RowProps) => (
  <View style={styles.row}>
    <View style={styles.rail}>
      <View style={[styles.dot, { backgroundColor: tint }]}>
        <Icon name={icon} size={14} color={color} strokeWidth={2.4} />
      </View>
      {last ? null : <View style={styles.line} />}
    </View>
    <View style={[styles.rowText, last ? null : { paddingBottom: gap }]}>
      <View style={styles.rowHead}>
        <AppText variant="label" style={styles.rowTitle}>
          {title}
        </AppText>
        {amount ? (
          <AppText variant="label" style={styles.rowTitle}>
            {amount}
          </AppText>
        ) : null}
      </View>
      <AppText variant="caption" color="muted">
        {body}
      </AppText>
    </View>
  </View>
);

/**
 * The offer: price, credits and what is charged when. Every number and date comes from the server's prices, so the card can
 * never promise something else than what Razorpay takes. `timeline={false}` = only the head (Credits & plan).
 */
export const OfferCard = ({ billing, timeline = true, density = 0 }: { billing: Billing; timeline?: boolean; density?: Density }) => {
  const t = useT().billing;
  const p = billing.prices;
  const trial = billing.trialAvailable;
  const credits = trial ? p.trialCredits : p.monthlyCredits;
  const next = firstCharge(p, trial);
  const gap = density === 0 ? spacing.md : density === 1 ? spacing.sm : 4;
  const price = `₹${trial ? p.trialInr : p.monthlyInr}`;
  return (
    <LinearGradient colors={['rgba(255,200,87,0.13)', 'rgba(255,255,255,0.05)']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[styles.card, density > 0 ? { padding: density === 1 ? 14 : spacing.md } : null]}>
      <View style={styles.head}>
        <View style={{ flex: 1, gap: 2 }}>
          <AppText variant="title" style={{ fontFamily: fonts.bold }}>
            {trial ? t.trialName(p.trialDays) : t.monthlyName}
          </AppText>
          <AppText variant="bodySm" color="textSecondary">
            {t.creditsAreVideos(credits, videosFor(credits, p.videoCredits))}
          </AppText>
        </View>
        <View style={{ alignItems: 'flex-end' }}>
          <AppText maxScale={FONT_CAP_TIGHT} style={styles.amount}>
            {price}
          </AppText>
          <AppText variant="caption" color="muted">
            {trial ? t.today : t.perMonth}
          </AppText>
        </View>
      </View>
      {timeline ? (
        <View style={[styles.timeline, density > 0 ? { marginTop: spacing.sm, paddingTop: density === 1 ? spacing.md : spacing.sm } : null]}>
          <TimelineRow gap={gap} icon="bolt" color={colors.gold} tint="rgba(255,200,87,0.18)" title={t.todayTitle} body={t.todayBody(credits)} amount={price} />
          <TimelineRow gap={gap} icon="refresh" color={colors.violetSoft} tint="rgba(124,92,255,0.24)" title={next} body={t.thenMonthly(p.monthlyCredits)} amount={`₹${p.monthlyInr}`} />
          <TimelineRow gap={gap} icon="check" color={colors.success} tint="rgba(43,217,124,0.16)" title={t.cancelTitleShort} body={trial ? t.cancelBefore(next, p.monthlyInr) : t.cancelMonthly} last />
        </View>
      ) : null}
    </LinearGradient>
  );
};

const styles = StyleSheet.create({
  card: { borderRadius: radius.xxl, borderWidth: 1, borderColor: 'rgba(255,200,87,0.4)', padding: spacing.lg, overflow: 'hidden' },
  head: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  amount: { fontFamily: fonts.extrabold, fontSize: 32, lineHeight: 38, letterSpacing: -1, color: colors.gold },
  timeline: { marginTop: spacing.md, paddingTop: spacing.lg, borderTopWidth: 1, borderColor: colors.border },
  row: { flexDirection: 'row', gap: spacing.md },
  rail: { width: 26, alignItems: 'center' },
  dot: { width: 26, height: 26, borderRadius: 13, alignItems: 'center', justifyContent: 'center' },
  line: { flex: 1, width: 2, marginVertical: 2, borderRadius: 1, backgroundColor: colors.border },
  rowText: { flex: 1, gap: 1 },
  rowHead: { flexDirection: 'row', justifyContent: 'space-between', gap: spacing.sm, minHeight: 18 },
  rowTitle: { fontSize: 14, flexShrink: 1 },
});
