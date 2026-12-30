import { StyleSheet, View } from 'react-native';
import { router } from 'expo-router';
import Animated from 'react-native-reanimated';
import { useBilling, useCancelPlan } from '@/api/hooks';
import type { Billing, CreditEntry } from '@/api/types';
import { AppText, Badge, Button, GlassCard, Icon, LoadingView, OfferCard, Screen, showAlert, TopBar, type IconName } from '@/components';
import { useT } from '@/i18n';
import { colors, enterUp, fonts, FONT_CAP_TIGHT, radius, screenPadding, spacing, stagger } from '@/theme';
import { dayMonth, shortDate } from '@/utils/format';

const KIND_ICON: Record<CreditEntry['kind'], IconName> = {
  trial: 'bolt', monthly: 'refresh', admin: 'heart', scratch: 'star', video: 'film', free_video: 'film', returned: 'arrowRight', expired: 'clock', cleared: 'close',
};

const PlanCard = ({ billing }: { billing: Billing }) => {
  const t = useT().billing;
  const tr = useT();
  const cancel = useCancelPlan();
  const plan = billing.plan;
  if (!plan) return null;
  const end = plan.endsAt ? dayMonth(plan.endsAt) : '';
  const ask = () =>
    showAlert(t.cancelTitle, t.cancelBody(end), [
      { text: t.keep, style: 'cancel' },
      {
        text: t.cancelPlan,
        style: 'destructive',
        onPress: () =>
          cancel.mutate(undefined, {
            onSuccess: () => showAlert(t.cancelled, t.endsOn(end), undefined, { tone: 'success' }),
            onError: (e) => showAlert(t.cancelFailed, e instanceof Error ? e.message : tr.common.pleaseTryAgain, undefined, { tone: 'error' }),
          }),
      },
    ]);
  const body = plan.state === 'cancelled' ? t.endsOn(end) : plan.state === 'payment_failed' ? t.failedBody : plan.nextChargeAt ? t.nextCharge(plan.monthlyInr, dayMonth(plan.nextChargeAt)) : '';
  return (
    <GlassCard padding={spacing.lg} style={{ gap: spacing.md }}>
      <View style={styles.row}>
        <AppText variant="title" style={{ flex: 1 }}>
          {t.plan}
        </AppText>
        <Badge label={t.state[plan.state]} tone={plan.state === 'active' ? 'success' : plan.state === 'trial' ? 'gold' : plan.state === 'payment_failed' ? 'pink' : 'dark'} />
      </View>
      <AppText variant="bodySm" color="textSecondary">
        {body}
      </AppText>
      {plan.testMode ? (
        <AppText variant="caption" color="gold">
          {t.testMode}
        </AppText>
      ) : null}
      {plan.canCancel ? <Button variant="glass" label={t.cancelPlan} loading={cancel.isPending} onPress={ask} /> : null}
    </GlassCard>
  );
};

/** Profile → Credits & plan: balance, plan (or the offer), history. */
export default function Credits() {
  const tr = useT();
  const t = tr.billing;
  const { data, isPending, refetch } = useBilling();
  return (
    <Screen glow="violet" contentStyle={{ gap: spacing.lg }} bottomInset={24}>
      <TopBar title={t.title} />
      {isPending ? (
        <LoadingView minHeight={360} />
      ) : !data ? (
        <View style={styles.pad}>
          <AppText variant="title" align="center">
            {t.loadFailed}
          </AppText>
          <Button variant="glass" label={tr.common.tryAgain} onPress={() => void refetch()} />
        </View>
      ) : (
        <View style={styles.pad}>
          <Animated.View entering={enterUp(stagger(0))}>
            <GlassCard padding={spacing.xl} style={styles.balance}>
              <AppText variant="bodySm" color="muted">
                {t.balance}
              </AppText>
              <View style={styles.number}>
                <Icon name="bolt" size={28} color={colors.gold} strokeWidth={2.2} />
                <AppText maxScale={FONT_CAP_TIGHT} style={styles.big}>
                  {data.unlimited ? t.unlimited : data.credits}
                </AppText>
              </View>
              {data.unlimited ? null : (
                <AppText variant="bodySm" color="textSecondary" align="center">
                  {data.freeVideo && data.credits === 0 ? t.freeVideo : t.enoughFor(Math.floor(data.credits / data.prices.videoCredits))}
                </AppText>
              )}
              {data.freeVideo && data.credits > 0 && !data.unlimited ? (
                <AppText variant="caption" color="gold">
                  {t.plusFree}
                </AppText>
              ) : null}
            </GlassCard>
          </Animated.View>
          <Animated.View entering={enterUp(stagger(1))} style={{ gap: spacing.lg }}>
            <PlanCard billing={data} />
            {data.plan?.canCancel ? null : (
              <View style={{ gap: spacing.md }}>
                <OfferCard billing={data} timeline={false} />
                <Button label={data.trialAvailable ? t.startTrial(data.prices.trialInr) : t.startMonthly(data.prices.monthlyInr)} onPress={() => router.push('/plan')} />
              </View>
            )}
          </Animated.View>
          <Animated.View entering={enterUp(stagger(2))} style={{ gap: spacing.sm }}>
            <AppText variant="title">{t.history}</AppText>
            {data.history.length === 0 ? (
              <AppText variant="bodySm" color="muted">
                {t.noHistory}
              </AppText>
            ) : (
              <GlassCard tone="soft" padding={spacing.xs}>
                {data.history.map((h) => (
                  <View key={h.id} style={styles.entry}>
                    <Icon name={KIND_ICON[h.kind] ?? 'bolt'} size={18} color={colors.muted} />
                    <View style={{ flex: 1 }}>
                      <AppText variant="body">{t.kind[h.kind] ?? h.kind}</AppText>
                      <AppText variant="caption" color="muted">
                        {shortDate(h.createdAt)}
                      </AppText>
                    </View>
                    <AppText variant="label" style={{ color: h.delta > 0 ? colors.success : colors.textSecondary }}>
                      {h.delta === 0 ? t.free : h.delta > 0 ? `+${h.delta}` : `−${Math.abs(h.delta)}`}
                    </AppText>
                  </View>
                ))}
              </GlassCard>
            )}
          </Animated.View>
        </View>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  pad: { paddingHorizontal: screenPadding, gap: spacing.lg },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  balance: { alignItems: 'center', gap: spacing.xs, borderRadius: radius.xxl },
  number: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  big: { fontFamily: fonts.displayHeavy, fontSize: 46, lineHeight: 54, color: colors.text, includeFontPadding: false },
  entry: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingHorizontal: spacing.md, paddingVertical: spacing.md },
});
