import type { Checkout, VerifyCheckoutInput } from '@/api/types';
import { showAlert } from '@/components/AppAlert';
import { brand } from '@/config/brand';
import { env } from '@/config/env';
import { getT } from '@/i18n';
import { colors } from '@/theme';

/** The user closed Razorpay's page or the payment failed. */
export class CheckoutClosed extends Error {}

/**
 * Filled in on Razorpay's page so testers are not asked for a phone number and email. Test payments only: with live keys
 * Razorpay sends receipts and autopay notices there, so real users must give their own. The number is the sample from
 * Razorpay's docs: its page throws away 9999999999 and asks again.
 */
const TEST_CONTACT = { contact: '+919000090000', email: 'dummy@gmail.com' };

type Success = { razorpay_payment_id: string; razorpay_subscription_id?: string; razorpay_signature: string };
type RazorpayModule = { default: { open: (options: Record<string, unknown>) => Promise<Success> } };

/**
 * Opens Razorpay's own payment page (UPI, cards). Card and UPI details stay with Razorpay; we only get ids and a signature,
 * which the server checks. The amount is fixed by the subscription the server made.
 */
export const openCheckout = async (c: Checkout, description: string): Promise<VerifyCheckoutInput> => {
  if (env.useMock) {
    // Stands in for Razorpay's page (developer builds only, so English).
    const pays = await new Promise<boolean>((done) =>
      showAlert('Mock payment', `₹${c.amountInr}, ${description}`, [
        { text: 'Fail', style: 'cancel', onPress: () => done(false) },
        { text: 'Pay', onPress: () => done(true) },
      ]),
    );
    if (!pays) throw new CheckoutClosed('closed');
    return { paymentId: 'pay_mock', subscriptionId: c.subscriptionId, signature: 'mock' };
  }
  let sdk: RazorpayModule['default'];
  try {
    // Lazy: builds without billing do not contain the native module (react-native.config.js).
    sdk = (require('react-native-razorpay') as RazorpayModule).default;
  } catch {
    throw new Error(getT().billing.noSdk);
  }
  let paid: Success;
  try {
    paid = await sdk.open({
      key: c.keyId,
      subscription_id: c.subscriptionId,
      name: brand.name,
      description,
      ...(c.testMode ? { prefill: TEST_CONTACT } : null),
      theme: { color: colors.pink },
    });
  } catch (e) {
    throw new CheckoutClosed(e instanceof Error ? e.message : 'closed');
  }
  return { paymentId: paid.razorpay_payment_id, subscriptionId: c.subscriptionId, signature: paid.razorpay_signature };
};
