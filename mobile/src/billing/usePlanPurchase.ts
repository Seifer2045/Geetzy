import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import * as Haptics from 'expo-haptics';
import { api } from '@/api/client';
import { billingKey } from '@/api/hooks';
import { ApiError } from '@/api/http';
import type { Billing, Checkout, VerifyCheckoutInput } from '@/api/types';
import { showAlert } from '@/components/AppAlert';
import { getT } from '@/i18n';
import { CheckoutClosed, openCheckout } from './checkout';

/**
 * offer → opening (Razorpay's page) → confirming → success.
 * not_completed = closed or declined, nothing was added · slow = paid, but the server has not confirmed it yet.
 */
export type PurchaseStep = 'offer' | 'opening' | 'confirming' | 'success' | 'not_completed' | 'slow';

const CONFIRM_TRIES = 3;
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export const usePlanPurchase = (billing: Billing | undefined) => {
  const qc = useQueryClient();
  const [step, setStep] = useState<PurchaseStep>('offer');
  /** What the server answered: the success screen is drawn from this in one go, not from the query that updates a moment later. */
  const [paid, setPaid] = useState<{ billing: Billing; added: number } | null>(null);

  const buy = async () => {
    if (!billing || step === 'opening' || step === 'confirming') return;
    const t = getT();
    const { prices } = billing;
    const before = billing.credits;
    const succeed = (b: Billing) => {
      qc.setQueriesData({ queryKey: billingKey }, b);
      setPaid({ billing: b, added: b.credits - before });
      setStep('success'); // the screen buzzes itself, when the coin lands
    };

    setStep('opening');
    let checkout: Checkout;
    let receipt: VerifyCheckoutInput;
    try {
      checkout = await api.subscribe({ offerId: prices.offerId });
      receipt = await openCheckout(checkout, checkout.kind === 'trial' ? t.billing.trialName(prices.trialDays) : t.billing.monthlyName);
    } catch (e) {
      if (!(e instanceof CheckoutClosed)) {
        // Not opened at all. A price changed in the admin meanwhile: load it and show it before anything is paid.
        const changed = e instanceof ApiError && e.code === 'offer_changed';
        await qc.invalidateQueries({ queryKey: billingKey });
        setStep('offer');
        showAlert(changed ? t.billing.changedTitle : t.billing.failTitle, e instanceof Error ? e.message : t.common.pleaseTryAgain, undefined, {
          tone: changed ? 'info' : 'error',
        });
        return;
      }
      // A UPI payment can go through although the page was closed: ask the server before saying "not completed".
      setStep('confirming');
      const now = await api.getBilling().catch(() => null);
      if (now && now.credits > before) {
        succeed(now);
        return;
      }
      setStep('not_completed');
      void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      return;
    }

    setStep('confirming');
    for (let n = 1; n <= CONFIRM_TRIES; n++) {
      const b = await api.verifyCheckout(receipt).catch(() => null); // safe to repeat: a payment gives its credits once
      if (b && b.credits > before) {
        succeed(b);
        return;
      }
      if (n < CONFIRM_TRIES) await wait(2000);
    }
    setStep('slow'); // Razorpay took the payment; its webhook still brings the credits
    void qc.invalidateQueries({ queryKey: billingKey });
  };

  return { buy, step, paid, backToOffer: () => setStep('offer') };
};
