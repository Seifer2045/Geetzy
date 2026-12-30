import { router } from 'expo-router';
import { queryClient } from '@/api/cache';
import { billingKey } from '@/api/hooks';
import type { Billing } from '@/api/types';
import { showAlert } from '@/components/AppAlert';
import { getT } from '@/i18n';
import { dayMonth } from '@/utils/format';

/**
 * A video needs more credits. New users and ended plans get the full-screen offer (app/plan.tsx); the draft stays as it is
 * underneath. On a running plan there is nothing to buy, so a short message says when the next credits come.
 */
export const openPaywall = () => {
  const billing = queryClient.getQueriesData<Billing>({ queryKey: billingKey }).find(([, b]) => b)?.[1];
  const plan = billing?.plan;
  if (plan?.canCancel && plan.state !== 'payment_failed' && plan.nextChargeAt) {
    const t = getT().billing;
    showAlert(t.waitTitle, t.waitBody(plan.monthlyCredits, dayMonth(plan.nextChargeAt)));
    void queryClient.invalidateQueries({ queryKey: billingKey });
    return;
  }
  router.push({ pathname: '/plan', params: { from: 'video' } });
};
